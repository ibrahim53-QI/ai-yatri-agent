# tools.py
# Tool registry and placeholder implementations.
#
# Each tool is a plain Python function that:
#   - accepts keyword arguments matching what the LLM will pass in "args"
#   - returns a plain string (the "observation" fed back to the LLM)
#
# The TOOLS dict maps the tool name (as the LLM knows it) to its function.
# This is the only place you need to touch when adding a new tool.

import os
import subprocess
import sys
from typing import Callable, Any
from config import WORKSPACE_DIR


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_path(path: str) -> str:
    """
    Resolve a path relative to WORKSPACE_DIR and ensure it stays inside it.
    Raises ValueError if the path tries to escape the workspace (path traversal).
    """
    workspace = os.path.realpath(WORKSPACE_DIR)
    full = os.path.realpath(os.path.join(workspace, path))
    if not full.startswith(workspace + os.sep) and full != workspace:
        raise ValueError(f"Path '{path}' escapes the workspace directory.")
    return full


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def read_file(path: str) -> str:
    """Read a file from the workspace and return its contents."""
    try:
        full_path = _safe_path(path)
        with open(full_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return f"Error: file '{path}' not found in workspace."
    except Exception as exc:
        return f"Error reading '{path}': {exc}"


def write_file(path: str, content: str) -> str:
    """Write content to a file in the workspace, creating directories as needed."""
    try:
        full_path = _safe_path(path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"File '{path}' written successfully ({len(content)} bytes)."
    except Exception as exc:
        return f"Error writing '{path}': {exc}"


def run_python(code: str) -> str:
    """Execute a Python code snippet (or file name) and return its stdout + stderr."""
    try:
        stripped = code.strip()
        # If the model passed a filename (e.g. 'hello.py') to run_python, run that file
        if stripped.endswith(".py") and "\n" not in stripped:
            full_path = os.path.join(WORKSPACE_DIR, stripped)
            if os.path.isfile(full_path):
                return run_file(stripped)

        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=WORKSPACE_DIR,
        )
        output_parts = []
        if result.stdout:
            output_parts.append(result.stdout)
        if result.stderr:
            output_parts.append(f"[stderr]\n{result.stderr}")
        if result.returncode != 0:
            output_parts.append(f"[exit code: {result.returncode}]")
        return "\n".join(output_parts) if output_parts else "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: code execution timed out after 30 seconds."
    except Exception as exc:
        return f"Error running code: {exc}"


def run_file(path: str) -> str:
    """Run a Python file that already exists in the workspace."""
    try:
        full_path = _safe_path(path)
        result = subprocess.run(
            [sys.executable, full_path],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=WORKSPACE_DIR,
        )
        output_parts = []
        if result.stdout:
            output_parts.append(result.stdout)
        if result.stderr:
            output_parts.append(f"[stderr]\n{result.stderr}")
        if result.returncode != 0:
            output_parts.append(f"[exit code: {result.returncode}]")
        return "\n".join(output_parts) if output_parts else "(no output)"
    except subprocess.TimeoutExpired:
        return f"Error: running '{path}' timed out after 30 seconds."
    except Exception as exc:
        return f"Error running '{path}': {exc}"


def list_files(directory: str = ".") -> str:
    """List files in a workspace directory."""
    try:
        full_path = _safe_path(directory)
        entries = os.listdir(full_path)
        if not entries:
            return f"Directory '{directory}' is empty."
        return "\n".join(sorted(entries))
    except FileNotFoundError:
        return f"Error: directory '{directory}' not found in workspace."
    except Exception as exc:
        return f"Error listing '{directory}': {exc}"


# ---------------------------------------------------------------------------
# Registry — the agent loop looks tools up here by name
# ---------------------------------------------------------------------------

TOOLS: dict[str, Callable[..., Any]] = {
    "read_file":  read_file,
    "write_file": write_file,
    "run_python": run_python,
    "run_file":   run_file,
    "list_files": list_files,
}

TOOL_NAMES = ", ".join(TOOLS.keys())


def get_tool(name: str) -> Callable[..., Any] | None:
    """Return the tool function for the given name, or None if unknown."""
    return TOOLS.get(name)


def tool_descriptions() -> str:
    """
    Return a human-readable summary of available tools.
    Can be injected into the system prompt so the LLM knows what it can call.
    """
    lines = ["Available tools:"]
    descriptions = {
        "read_file":  "read_file(path)              — Read a file from the workspace.",
        "write_file": "write_file(path, content)    — Write content to a file.",
        "run_python": "run_python(code)              — Execute a Python code snippet.",
        "run_file":   "run_file(path)               — Run a Python file from the workspace.",
        "list_files": "list_files(directory='.')     — List files in a directory.",
    }
    for name, desc in descriptions.items():
        lines.append(f"  • {desc}")
    return "\n".join(lines)
