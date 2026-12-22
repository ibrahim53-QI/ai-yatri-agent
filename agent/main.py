# main.py
# Entry point for the agent.
# Run with:  python main.py
# Or with a task:  python main.py "Write a Python function that reverses a string"

import sys
import agent_loop


def main() -> None:
    # Accept the task from the command line, or prompt interactively.
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
    else:
        print("AI Coding Agent v0.1")
        print("Type your coding task below (Ctrl+C to exit).\n")
        task = input("Task: ").strip()

    if not task:
        print("No task provided. Exiting.")
        sys.exit(1)

    print(f"\nRunning agent on task: {task!r}\n")
    result = agent_loop.run(task)

    print("\n" + "=" * 60)
    print("FINAL ANSWER")
    print("=" * 60)
    print(result)


if __name__ == "__main__":
    main()
