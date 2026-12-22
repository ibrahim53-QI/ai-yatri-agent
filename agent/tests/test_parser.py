"""
tests/test_parser.py
Unit tests for parse_llm_response() — covers all protocol cases.

Run from the agent/ directory:
    python -m pytest tests/ -v
or directly:
    python tests/test_parser.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agent_loop import parse_llm_response

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def assert_tool_call(response: str, expected_tool: str, label: str) -> None:
    rtype, data = parse_llm_response(response)
    assert rtype == "tool_call", (
        f"[FAIL] {label}: expected 'tool_call', got {rtype!r}\n"
        f"       response: {response!r}"
    )
    assert data["tool"] == expected_tool, (
        f"[FAIL] {label}: expected tool={expected_tool!r}, got {data['tool']!r}"
    )
    print(f"[PASS] {label} → tool={data['tool']!r}  args={data['args']}")


def assert_final_answer(response: str, label: str) -> None:
    rtype, data = parse_llm_response(response)
    assert rtype == "final_answer", (
        f"[FAIL] {label}: expected 'final_answer', got {rtype!r}\n"
        f"       response: {response!r}"
    )
    print(f"[PASS] {label}")


def assert_invalid_multi(response: str, label: str) -> None:
    rtype, data = parse_llm_response(response)
    assert rtype == "invalid_multi", (
        f"[FAIL] {label}: expected 'invalid_multi', got {rtype!r}\n"
        f"       response: {response!r}"
    )
    print(f"[PASS] {label}")


# ─────────────────────────────────────────────────────────────────────────────
# Test cases
# ─────────────────────────────────────────────────────────────────────────────

def test_single_valid_tool_call_plain_json():
    """T1: clean JSON, the ideal LLM response."""
    assert_tool_call(
        '{"tool": "write_file", "args": {"path": "hello.py", "content": "print(42)"}}',
        "write_file",
        "T1 single valid tool call (plain JSON)",
    )


def test_single_valid_tool_call_json_fence():
    """T2: tool call wrapped in ```json fence."""
    assert_tool_call(
        '```json\n{"tool": "run_python", "args": {"code": "print(1)"}}\n```',
        "run_python",
        "T2 single valid tool call (json fence)",
    )


def test_single_valid_tool_call_python_fence():
    """T3: tool call wrapped in ```python fence."""
    assert_tool_call(
        '```python\n{"tool": "run_file", "args": {"path": "hello.py"}}\n```',
        "run_file",
        "T3 single valid tool call (python fence)",
    )


def test_single_valid_tool_call_prose_before():
    """T4: prose before the JSON block (LLM narrates then gives JSON)."""
    assert_tool_call(
        'I will create the file now.\n{"tool": "write_file", "args": {"path": "x.py", "content": "pass"}}',
        "write_file",
        "T4 single valid tool call (prose before JSON)",
    )


def test_nested_braces_in_content():
    """T5: JSON value contains its own braces — must not break the parser."""
    assert_tool_call(
        '{"tool": "write_file", "args": {"path": "a.py", "content": "def f():\\n    return {}"}}',
        "write_file",
        "T5 single valid tool call (nested braces in content)",
    )


def test_final_answer_plain_text():
    """T6: plain text with no JSON → final answer."""
    assert_final_answer(
        "The task is complete. The file was created and ran successfully.",
        "T6 final answer (plain text)",
    )


def test_final_answer_with_non_tool_json():
    """T7: JSON present but no 'tool' key → final answer."""
    assert_final_answer(
        'Here is the result: {"status": "ok", "output": "Hello"}',
        "T7 final answer (JSON without 'tool' key)",
    )


def test_multiple_json_objects_in_one_response():
    """
    T8: THE KEY BUG — LLM returns two tool-call JSON blocks in one response.
    Must be treated as INVALID, not silently picking the first one.
    """
    response = (
        '{"tool": "write_file", "args": {"path": "hello.py", "content": "print(1)"}}\n'
        '{"tool": "run_python", "args": {"code": "import hello"}}'
    )
    assert_invalid_multi(response, "T8 multiple JSON objects → invalid_multi")


def test_tool_call_followed_by_prose():
    """
    T9: tool call JSON then final-answer prose in same response.
    The tool call takes priority (prose is ignored); the JSON is extracted.
    There is exactly one valid tool call object — this should parse as tool_call,
    not final_answer, because the JSON is there and must be executed first.
    """
    response = (
        '{"tool": "write_file", "args": {"path": "hello.py", "content": "print(1)"}}\n'
        "The file has been written successfully."
    )
    # Exactly one tool call object — should be extracted safely
    assert_tool_call(response, "write_file", "T9 tool call + trailing prose (single JSON)")


def test_tool_call_and_prose_plus_second_json():
    """
    T10: tool call JSON, then prose, then ANOTHER tool-call JSON.
    Two valid tool calls → invalid_multi.
    """
    response = (
        '{"tool": "write_file", "args": {"path": "hello.py", "content": "print(1)"}}\n'
        "Now I will run it.\n"
        '{"tool": "run_python", "args": {"code": "import hello"}}'
    )
    assert_invalid_multi(
        response,
        "T10 two tool calls with prose between → invalid_multi",
    )


def test_repeated_identical_tool_calls_are_a_loop_concern():
    """
    T11: a single tool call that happens to be the same as a prior one.
    parse_llm_response itself doesn't track history — that's the loop's job.
    So this should parse as a normal tool_call; the loop adds stall detection.
    """
    response = '{"tool": "run_python", "args": {"code": "print(42)"}}'
    assert_tool_call(response, "run_python", "T11 repeated call (parser sees one valid call)")


def test_empty_response():
    """T12: empty string → final answer (nothing to execute)."""
    assert_final_answer("", "T12 empty response")


def test_whitespace_only_response():
    """T13: whitespace only → final answer."""
    assert_final_answer("   \n\t  ", "T13 whitespace-only response")


# ─────────────────────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        test_single_valid_tool_call_plain_json,
        test_single_valid_tool_call_json_fence,
        test_single_valid_tool_call_python_fence,
        test_single_valid_tool_call_prose_before,
        test_nested_braces_in_content,
        test_final_answer_plain_text,
        test_final_answer_with_non_tool_json,
        test_multiple_json_objects_in_one_response,
        test_tool_call_followed_by_prose,
        test_tool_call_and_prose_plus_second_json,
        test_repeated_identical_tool_calls_are_a_loop_concern,
        test_empty_response,
        test_whitespace_only_response,
    ]

    passed = 0
    failed = 0
    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except AssertionError as e:
            print(e)
            failed += 1
        except Exception as e:
            print(f"[ERROR] {test_fn.__name__}: {e}")
            failed += 1

    print(f"\n{'='*50}")
    print(f"Results: {passed}/{len(tests)} passed, {failed} failed.")
    print(f"{'='*50}")
    sys.exit(0 if failed == 0 else 1)
