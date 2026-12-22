# AI Yatri Agent

### A Local LLM-Powered AI Coding Agent with Tool Execution and Evaluation

AI Yatri Agent is a Python-based AI coding agent that uses a locally running Large Language Model (LLM) to interpret user instructions, interact with a workspace, and perform coding-related tasks through tool execution.

The project explores the architecture of tool-using AI agents, including LLM interaction, execution loops, workspace operations, and agent evaluation.

## Overview

Unlike a conventional chatbot that only generates text, this project implements an agent execution loop that allows an LLM to interact with external tools and perform operations within a controlled workspace.

The system uses Ollama to run a local language model and Python to implement the agent logic and tool interfaces.

## Architecture

The project is organised into modular components:

| Component | Responsibility |
|---|---|
| `main.py` | Application entry point |
| `config.py` | Configuration management |
| `llm.py` | Local LLM interaction |
| `agent_loop.py` | Agent execution loop |
| `tools.py` | Tool definitions and execution |
| `scorecard.py` | Agent evaluation and scoring |
| `telemetry.py` | Execution monitoring and telemetry |
| `tests/` | Tests for core components |
| `workspace/` | Workspace for agent operations |

## Key Features

- **Local LLM Integration:** Uses Ollama to interact with a locally hosted language model.
- **Tool Execution:** Provides tools for file operations and Python code execution.
- **Agent Execution Loop:** Implements a structured loop for processing instructions and tool interactions.
- **Telemetry:** Collects information about agent execution.
- **Agent Evaluation:** Includes an Agent Quality Scorecard component.
- **Testing:** Contains tests for parser, telemetry, and scorecard components.

## Technology Stack

- Python
- Ollama
- Qwen 2.5 Coder 7B
- Large Language Models
- ReAct-style Agent Architecture

## Project Structure

```text
ai-yatri-agent/
│
└── agent/
    ├── main.py
    ├── config.py
    ├── llm.py
    ├── agent_loop.py
    ├── tools.py
    ├── scorecard.py
    ├── telemetry.py
    ├── requirements.txt
    ├── README.md
    │
    ├── tests/
    └── workspace/
```

## Getting Started

### Prerequisites

- Python 3.10 or later
- Ollama installed and running
- Qwen 2.5 Coder model available locally

### Installation

Clone the repository:

```bash
git clone https://github.com/ibrahim53-QI/ai-yatri-agent.git
cd ai-yatri-agent/agent
```

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Pull the model through Ollama:

```bash
ollama pull qwen2.5-coder:7b
```

Start the agent:

```bash
python main.py
```

## Testing

The project includes tests covering core components such as parsing, telemetry, and scorecard functionality.

Run the test suite using:

```bash
pytest
```

## Project Status

This project is an ongoing exploration of local LLM-powered agent systems, tool execution, and agent evaluation.

Further development will focus on improving execution reliability, tool handling, evaluation, and overall agent capabilities.

## Author

**Ibrahim Faheem**

Electronics and Communication Engineering  
Interested in AI Engineering, Agentic Systems, and Software Development.

GitHub: [ibrahim53-QI](https://github.com/ibrahim53-QI)
