# agent_loop.py
# The core "think → act → observe" loop.
#
# Architecture (ReAct-style):
#
#   User task
#       │
#       ▼
#   ┌─────────────────────────────────┐
#   │  Build/update message history   │
#   └───────────────┬─────────────────┘
#                   │
#                   ▼
#   ┌─────────────────────────────────┐
#   │  Send history to LLM (llm.py)   │  ← THINK
#   └───────────────┬─────────────────┘
#                   │
#                   ▼
#   ┌─────────────────────────────────┐
#   │  Parse LLM response             │
#   │  Is it a tool call or an        │
#   │  answer?                        │
#   └───┬───────────────────┬─────────┘
#       │ tool call          │ final answer
#       ▼                   ▼
#   ┌──────────┐       ┌──────────────┐
#   │  Execute │       │  Return text │
#   │  tool    │  ACT  │  to user     │
#   └────┬─────┘       └──────────────┘
#        │
#        ▼
#   ┌──────────────────┐
#   │  Append result   │  ← OBSERVE
#   │  to history      │
#   └────────┬─────────┘
#            │
#            └──► loop back to THINK

import json
import re
import time
from config import MAX_ITERATIONS
import llm
from scorecard import report_session_to_scorecard
from telemetry import TelemetryCollector
import tools as tool_registry


# ---------------------------------------------------------------------------
# JSON extraction helpers
# ---------------------------------------------------------------------------

def _find_outermost_json(text: str) -> str | None:
    """
    Scan `text` for the first outermost JSON object {...} and return it as a
    string.  Uses a bracket-counter so nested braces inside string values are
    handled correctly.  Returns None if no complete object is found.
    """
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_string = False
    escape_next = False
    for i, ch in enumerate(text[start:], start=start):
        if escape_next:
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None  # unbalanced braces


def _find_all_json_objects(text: str) -> list[str]:
    """
    Return every top-level JSON object found in `text`, in order.
    Used to detect responses that contain multiple {...} blocks.
    """
    objects: list[str] = []
    pos = 0
    while pos < len(text):
        sub = text[pos:]
        obj = _find_outermost_json(sub)
        if obj is None:
            break
        objects.append(obj)
        # Advance past this object to find the next one
        pos += sub.index(obj) + len(obj)
    return objects


def _strip_fences(text: str) -> str:
    """
    Remove markdown code fences so we can parse the raw JSON inside.
    Handles ```json, ```python, or plain ``` fences.
    Returns the inner content, or the original text stripped.
    """
    fenced = re.search(r"```[a-zA-Z]*\s*([\s\S]*?)```", text)
    if fenced:
        return fenced.group(1).strip()
    return text.strip()


def _try_parse_tool_call(raw: str) -> dict | None:
    """
    Try to parse `raw` as a JSON object conforming to the tool-call protocol:
        {"tool": "<name>", "args": {...}}
    Returns the parsed tool-call dict on success, None otherwise.
    """
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "tool" in data:
            return {
                "tool": str(data["tool"]),
                "args": data.get("args", {}) if isinstance(data.get("args"), dict) else {},
            }
    except (json.JSONDecodeError, ValueError):
        pass
    return None


def parse_llm_response(response: str) -> tuple[str, dict | None]:
    """
    Classify an LLM response as a tool call or a final answer.

    Protocol rules (enforced here):
    ─────────────────────────────
    • ONE action per turn.  The LLM must return EITHER a single tool-call
      JSON object OR plain-text prose — never both, never multiple JSON
      objects.
    • If multiple JSON objects are present in the response, we treat the
      response as INVALID and return a special "invalid_multi" type so the
      loop can relay the error back to the LLM and ask it to retry.
    • If a single valid tool-call JSON is found (even when wrapped in a
      fence or preceded/followed by prose) it is extracted and returned.
    • A response with no valid tool-call JSON is treated as a final answer.

    Returns
    -------
    ("tool_call",      {"tool": str, "args": dict})  — exactly one valid call
    ("invalid_multi",  {"raw": str})                 — multiple JSON blocks
    ("final_answer",   None)                         — no tool call detected
    """
    # ── Step 1: strip fences and try the whole de-fenced text first ────────
    de_fenced = _strip_fences(response)
    tool_call = _try_parse_tool_call(de_fenced)
    if tool_call:
        # De-fenced block is a valid single tool call.
        # Still need to confirm there's not a *second* JSON object lurking in
        # the original response outside the fence.
        all_objects = _find_all_json_objects(response)
        valid_calls = [o for o in all_objects if _try_parse_tool_call(o)]
        if len(valid_calls) > 1:
            return "invalid_multi", {"raw": response}
        return "tool_call", tool_call

    # ── Step 2: scan raw response for all outermost JSON objects ───────────
    all_objects = _find_all_json_objects(response)
    valid_calls = [o for o in all_objects if _try_parse_tool_call(o)]

    if len(valid_calls) > 1:
        # Multiple tool calls in one response — protocol violation
        return "invalid_multi", {"raw": response}

    if len(valid_calls) == 1:
        tool_call = _try_parse_tool_call(valid_calls[0])
        return "tool_call", tool_call

    # ── Step 3: no tool call found — this is a final answer ────────────────
    return "final_answer", None


# ---------------------------------------------------------------------------
# Loop-stall detection
# ---------------------------------------------------------------------------

def _make_call_key(tool_name: str, tool_args: dict) -> str:
    """
    Stable string key for a (tool_name, args) pair so we can detect repeats.
    We sort the args dict so key order doesn't matter.
    """
    return json.dumps({"tool": tool_name, "args": tool_args}, sort_keys=True)


# ---------------------------------------------------------------------------
# Main agent loop
# ---------------------------------------------------------------------------

def run(task: str) -> str:
    """
    Run the ReAct agent loop for the given task and return the final answer.

    One action per iteration — enforced by parse_llm_response().

    Stops when:
    • The LLM returns a plain-text final answer (no tool call JSON).
    • The same (tool, args) pair is requested twice in a row → stall guard.
    • The LLM returns multiple JSON objects in one response → error fed back.
    • MAX_ITERATIONS is reached.

    At the end of the session, collects metrics and reports the session to
    the Agent Quality Scorecard API.
    """
    start_time = time.time()
    history = [
        llm.make_system_message(),
        llm.make_user_message(task),
    ]

    telemetry = TelemetryCollector()
    valid_tools = list(tool_registry.TOOLS.keys())
    last_call_key: str | None = None   # for stall detection

    tool_calls_count = 0
    errors_count = 0
    total_tokens = 0
    has_token_info = False
    status = "failed"
    final_response: str | None = None

    try:
        for iteration in range(1, MAX_ITERATIONS + 1):
            print(f"\n{'='*60}")
            print(f"  Iteration {iteration} / {MAX_ITERATIONS}")
            print(f"{'='*60}")

            # ── THINK ────────────────────────────────────────────────────────
            response, tokens = llm.chat(history)
            if tokens is not None:
                has_token_info = True
                total_tokens += tokens

            print(f"\n[THINK] LLM response:\n{response}\n")

            # Append the assistant turn so the LLM keeps full context
            history.append(llm.make_assistant_message(response))

            # Classify: tool call, invalid multi-action, or final answer?
            response_type, payload = parse_llm_response(response)

            # ── FINAL ANSWER ─────────────────────────────────────────────────
            if response_type == "final_answer":
                print("[DONE] LLM gave a final answer — task complete.")
                status = "completed"
                final_response = response
                break

            # ── PROTOCOL VIOLATION: multiple tool calls in one response ───────
            if response_type == "invalid_multi":
                errors_count += 1
                error_msg = (
                    "Protocol error: you returned multiple JSON tool-call objects "
                    "in a single response. You must return exactly ONE action per "
                    "turn — either one tool call OR a final answer, never both and "
                    "never multiple tool calls. Please retry with a single action."
                )
                print(f"[INVALID] Multiple tool calls detected — feeding error back.\n")
                history.append(llm.make_tool_result_message("protocol_error", error_msg))
                continue  # give the LLM another chance without consuming a real tool call

            # ── ACT ──────────────────────────────────────────────────────────
            tool_call = payload
            tool_name = tool_call["tool"]
            tool_args = tool_call.get("args", {})
            call_key  = _make_call_key(tool_name, tool_args)

            tool_calls_count += 1
            print(f"[ACT]  Tool: '{tool_name}'")
            print(f"       Args: {json.dumps(tool_args, indent=2)}")

            # Stall guard: same (tool, args) twice in a row → diagnostic and stop
            if call_key == last_call_key:
                errors_count += 1
                status = "failed"
                msg = (
                    f"Agent stalled: '{tool_name}' was requested with identical "
                    f"arguments twice in a row.\n"
                    f"The last observation was already fed back — the LLM may be "
                    f"confused. Stopping to avoid an infinite loop.\n"
                    f"Args: {tool_args}"
                )
                print(f"[STALL] {msg}")
                final_response = msg
                break

            last_call_key = call_key

            # Track files written for evaluation telemetry
            if tool_name == "write_file":
                telemetry.record_file_written(
                    tool_args.get("path", ""), tool_args.get("content", "")
                )

            # Dispatch to the tool
            tool_fn = tool_registry.get_tool(tool_name)

            if tool_fn is None:
                errors_count += 1
                valid = ", ".join(valid_tools)
                observation = (
                    f"Error: '{tool_name}' is not a valid tool. "
                    f"The only valid tool names are: {valid}. "
                    f"Please retry using one of those exact names."
                )
            else:
                try:
                    observation = tool_fn(**tool_args)
                    if observation.startswith("Error") or "[exit code:" in observation:
                        errors_count += 1
                except TypeError as exc:
                    errors_count += 1
                    observation = (
                        f"Error: wrong arguments passed to '{tool_name}': {exc}. "
                        f"Check spelling and types of the argument names."
                    )
                except Exception as exc:
                    errors_count += 1
                    observation = f"Error running '{tool_name}': {exc}"

            # Track execution for evaluation telemetry
            telemetry.record_execution(tool_name, tool_args, observation)

            # ── OBSERVE ───────────────────────────────────────────────────────
            print(f"[OBSERVE] Result:\n{observation}\n")
            history.append(llm.make_tool_result_message(tool_name, observation))

        if final_response is None:
            status = "failed"
            final_response = (
                f"Agent stopped: reached the maximum of {MAX_ITERATIONS} iterations "
                f"without a final answer."
            )

    except Exception as exc:
        status = "failed"
        errors_count += 1
        final_response = f"Agent failed with unexpected error: {exc}"

    # Calculate final session metrics
    duration_seconds = max(0, int(time.time() - start_time))
    eval_metrics = telemetry.get_metrics()
    build_passed = eval_metrics["build_passed"]
    tests_total = eval_metrics["tests_total"]
    tests_passed = eval_metrics["tests_passed"]

    # Format session summary logging
    status_label = "Task completed" if status == "completed" else "Task failed"
    tests_str = f"{tests_passed}/{tests_total}" if tests_total is not None else "n/a"
    build_str = "passed" if build_passed is True else ("failed" if build_passed is False else "unknown")
    print(f"\n[SESSION]")
    print(f"{status_label}")
    print(f"Duration: {duration_seconds}s")
    print(f"Tool calls: {tool_calls_count}")
    print(f"Errors: {errors_count}")
    if has_token_info:
        print(f"Tokens: {total_tokens}")
    print(f"Tests: {tests_str}")
    print(f"Build: {build_str}")

    # Build session record conforming to Scorecard SessionCreate schema
    session_data = {
        "task": task[:2000],
        "status": status,
        "duration_seconds": duration_seconds,
        "tool_calls": tool_calls_count,
        "errors": errors_count,
        "tokens": total_tokens if has_token_info else None,
        "final_response": final_response[:20000] if final_response else None,
        "tests_total": tests_total,
        "tests_passed": tests_passed,
        "build_passed": build_passed,
    }

    # Submit to Scorecard (never fails the agent run if Scorecard is offline)
    report_session_to_scorecard(session_data)

    return final_response
