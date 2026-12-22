# llm.py
# Thin wrapper around the Ollama Python client.
# This is the only file that talks to Ollama directly.
# The rest of the agent calls send_message() and never imports ollama itself.

import ollama
from config import OLLAMA_HOST, OLLAMA_MODEL, SYSTEM_PROMPT


def build_client() -> ollama.Client:
    """Create and return a configured Ollama client."""
    return ollama.Client(host=OLLAMA_HOST)


def chat(messages: list[dict]) -> tuple[str, int | None]:
    """
    Send a conversation history to the LLM and return (content, tokens_used).

    If token counts are available from Ollama (prompt_eval_count + eval_count),
    they are summed and returned. Otherwise, tokens is None.
    """
    client = build_client()

    response = client.chat(
        model=OLLAMA_MODEL,
        messages=messages,
    )

    content = response["message"]["content"]

    # Extract token metrics if provided by Ollama
    prompt_tokens = getattr(response, "prompt_eval_count", None)
    if prompt_tokens is None and isinstance(response, dict):
        prompt_tokens = response.get("prompt_eval_count")

    eval_tokens = getattr(response, "eval_count", None)
    if eval_tokens is None and isinstance(response, dict):
        eval_tokens = response.get("eval_count")

    if prompt_tokens is not None or eval_tokens is not None:
        tokens = (prompt_tokens or 0) + (eval_tokens or 0)
    else:
        tokens = None

    return content, tokens


def send_message(messages: list[dict]) -> str:
    """
    Send a conversation history to the LLM and return the assistant's reply.
    Maintains backward compatibility for callers expecting only a string.
    """
    content, _ = chat(messages)
    return content


def make_system_message() -> dict:
    """Return the system message dict using the prompt defined in config."""
    return {"role": "system", "content": SYSTEM_PROMPT}


def make_user_message(content: str) -> dict:
    return {"role": "user", "content": content}


def make_assistant_message(content: str) -> dict:
    return {"role": "assistant", "content": content}


def make_tool_result_message(tool_name: str, result: str) -> dict:
    """
    Wrap a tool result as a user-turn message so the LLM can see it.
    We use the 'user' role because Ollama does not have a dedicated
    'tool' role in the same way the OpenAI API does.
    """
    content = f"[Tool result from '{tool_name}']\n{result}"
    return {"role": "user", "content": content}
