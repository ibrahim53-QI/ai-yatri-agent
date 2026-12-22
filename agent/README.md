# AI Coding Agent v0.1 — Learning Project

A minimal, from-scratch AI coding agent built to understand how agent loops work
**without** using any agent framework (no LangChain, LangGraph, CrewAI, etc.).

---

## Architecture

```
main.py          ← entry point (CLI)
  │
  └─► agent_loop.py   ← the THINK → ACT → OBSERVE loop
        │
        ├─► llm.py          ← wraps the Ollama Python client
        ├─► tools.py        ← tool registry + implementations
        └─► config.py       ← all tuneable settings
```

### The Agent Loop (ReAct-style)

```
User task
    │
    ▼
Build message history  (system prompt + user task)
    │
    ▼  ◄──────────────────────────────────────┐
THINK: send history to LLM                   │
    │                                         │
    ▼                                         │
Parse LLM response                           │
    ├── tool call? ──► ACT: execute tool     │
    │                       │                 │
    │               OBSERVE: append result ──┘
    │
    └── final answer? ──► return to user
```

---

## Quickstart

### 1. Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com) installed and running
- A model pulled, e.g.:  `ollama pull qwen2.5-coder:7b`

### 2. Install dependencies

```bash
cd agent
pip install -r requirements.txt
```

### 3. Run the agent

```bash
# Interactive mode
python main.py

# Or pass a task directly
python main.py "Write a Python function that sorts a list of dicts by a key"
```

---

## Configuration

Edit `config.py` to change:

| Setting | Default | Description |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `qwen2.5-coder:7b` | Model to use |
| `MAX_ITERATIONS` | `10` | Loop safety cap |
| `WORKSPACE_DIR` | `workspace/` | Where agent reads/writes files |

---

## Project Structure

| File | Purpose |
|---|---|
| `main.py` | CLI entry point — parses args, calls `agent_loop.run()` |
| `config.py` | Central config — hosts, model name, system prompt, limits |
| `llm.py` | Ollama wrapper — `send_message(history)` → response string |
| `tools.py` | Tool registry — maps names to functions the LLM can call |
| `agent_loop.py` | Core loop — THINK → ACT → OBSERVE cycle |
| `workspace/` | Sandbox directory the agent is allowed to read/write |
| `requirements.txt` | Python dependencies |

---

## Milestones

- [x] **v0.1** — Project structure and configuration
- [ ] **v0.2** — LLM integration: real Ollama calls, message history
- [ ] **v0.3** — Tool parsing: extract JSON tool calls from LLM responses
- [ ] **v0.4** — Tool implementation: `read_file`, `write_file`, `run_python`, `list_files`
- [ ] **v0.5** — Full loop: wire everything together and test end-to-end

---

## Key Concepts

**Message history** — The agent maintains a list of `{role, content}` dicts.
Every turn (both LLM replies and tool results) is appended so the model always
has full context.

**Tool call detection** — The LLM is instructed (via system prompt) to emit a
JSON block when it wants to use a tool.  The agent parses this JSON, dispatches
to the right function, and feeds the result back.

**ReAct pattern** — Think (LLM decides what to do) → Act (agent runs a tool) →
Observe (result goes back into history) → repeat.
