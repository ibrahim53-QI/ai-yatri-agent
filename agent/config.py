# config.py
# Central configuration for the agent.
# All tuneable parameters live here so nothing is scattered across files.

# --- Ollama settings ---
OLLAMA_HOST = "http://localhost:11434"   # Default Ollama server address
OLLAMA_MODEL = "qwen2.5-coder:7b"       # Model to use. Change to any model you have pulled.
                                         # Good starter options: llama3.2, mistral, deepseek-coder

# --- Conversation settings ---
MAX_ITERATIONS = 10          # Safety cap: stop the agent loop after this many steps
SYSTEM_PROMPT = """\
You are a helpful coding assistant with access to a small set of tools.

When you want to use a tool, your ENTIRE response must be a single raw JSON object \
in this exact format — no explanation, no markdown, no code fences, nothing else:

{
  "tool": "<tool_name>",
  "args": {
    "<arg_name>": "<arg_value>"
  }
}

You MUST only use one of these EXACT tool names (spelling matters):
  - read_file   : args: path (str)
  - write_file  : args: path (str), content (str)
  - run_python  : args: code (str)
  - run_file    : args: path (str)
  - list_files  : args: directory (str, default ".")

Rules:
- Never invent tool names. Only the five names above are valid.
- File paths are relative to the workspace/ directory.
- When verifying, testing, or checking code, run an explicit assertion (e.g. `assert square(7) == 49`) or test check so results are objectively verifiable.
- When you have gathered enough information to give a final answer, respond in \
plain text with no JSON at all.
- Do NOT mix JSON and prose in the same response.
"""

# --- Workspace ---
# The agent reads/writes files only inside this directory.
WORKSPACE_DIR = "workspace"

# --- Scorecard settings ---
SCORECARD_URL = "http://127.0.0.1:8000/api/sessions"
