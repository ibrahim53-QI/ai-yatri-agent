# telemetry.py
"""
Evaluation telemetry collector for the coding agent.
Captures objective verification results and build status from actual tool executions.
"""

import ast
import os
import re
from typing import Any

from config import WORKSPACE_DIR


class TelemetryCollector:
    """Collects objective evaluation telemetry during an agent session."""

    def __init__(self, workspace_dir: str = WORKSPACE_DIR) -> None:
        self.workspace_dir = workspace_dir
        self.python_files_written: list[str] = []
        self.python_code_executed: bool = False
        self.syntax_errors: list[str] = []
        self.test_runs: list[tuple[int, int]] = []

    def record_file_written(self, path: str, content: str) -> None:
        """Track file creation/updates and check syntax for Python files."""
        if path.endswith(".py"):
            self.python_files_written.append(path)
            try:
                ast.parse(content)
            except (SyntaxError, IndentationError) as exc:
                self.syntax_errors.append(f"Syntax error in {path}: {exc}")

    def record_execution(
        self, tool_name: str, args: dict[str, Any], observation: str
    ) -> None:
        """Analyze a code execution for build status and test results."""
        if tool_name not in ("run_python", "run_file"):
            return

        self.python_code_executed = True
        has_error = "[exit code:" in observation or observation.startswith("Error")
        returncode = 1 if has_error else 0

        # Check for syntax/indentation errors in execution output
        if returncode != 0 and ("SyntaxError:" in observation or "IndentationError:" in observation):
            self.syntax_errors.append(f"Execution syntax error: {observation[:100]}")

        # Extract code to inspect
        code_to_inspect: str | None = None
        if tool_name == "run_python":
            raw_code = args.get("code")
            if isinstance(raw_code, str):
                stripped = raw_code.strip()
                # If code argument was actually a filename ending in .py
                if stripped.endswith(".py") and "\n" not in stripped:
                    file_path = os.path.join(self.workspace_dir, stripped)
                    if os.path.isfile(file_path):
                        try:
                            with open(file_path, "r", encoding="utf-8") as f:
                                code_to_inspect = f.read()
                        except Exception:
                            code_to_inspect = raw_code
                    else:
                        code_to_inspect = raw_code
                else:
                    code_to_inspect = raw_code
        elif tool_name == "run_file":
            file_name = args.get("path")
            if isinstance(file_name, str):
                file_path = os.path.join(self.workspace_dir, file_name)
                if os.path.isfile(file_path):
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            code_to_inspect = f.read()
                    except Exception:
                        pass

        test_result = self._detect_test_results(code_to_inspect, observation, returncode)
        if test_result is not None:
            total, passed = test_result
            self.test_runs.append((total, passed))

    def _detect_test_results(
        self, code: str | None, observation: str, returncode: int
    ) -> tuple[int, int] | None:
        """
        Objectively detect test / verification outcomes.
        Returns (tests_total, tests_passed) or None if no tests were detected.
        """
        # 1. Pytest output detection
        pytest_pass = re.search(r"(\d+)\s+passed", observation)
        pytest_fail = re.search(r"(\d+)\s+failed", observation)
        pytest_err = re.search(r"(\d+)\s+errors?", observation)
        if pytest_pass or pytest_fail or pytest_err:
            p = int(pytest_pass.group(1)) if pytest_pass else 0
            f = int(pytest_fail.group(1)) if pytest_fail else 0
            e = int(pytest_err.group(1)) if pytest_err else 0
            total = p + f + e
            if total > 0:
                return total, p

        # 2. Unittest output detection
        unit_match = re.search(r"Ran\s+(\d+)\s+tests?", observation)
        if unit_match:
            total = int(unit_match.group(1))
            if total > 0:
                if "\nOK" in observation or observation.strip().endswith("OK"):
                    return total, total
                fail_match = re.search(r"failures=(\d+)", observation)
                err_match = re.search(r"errors=(\d+)", observation)
                failures = int(fail_match.group(1)) if fail_match else 0
                errors = int(err_match.group(1)) if err_match else 0
                passed = max(0, total - failures - errors)
                return total, passed

        # 3. Doctest output detection
        doc_match = re.search(r"(\d+)\s+passed and\s+(\d+)\s+failed", observation)
        if doc_match:
            p = int(doc_match.group(1))
            f = int(doc_match.group(2))
            return p + f, p

        # 4. AST inspection of executed Python code
        if code:
            try:
                tree = ast.parse(code)
            except (SyntaxError, IndentationError):
                return None

            assert_nodes = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
            raise_nodes = [
                n
                for n in ast.walk(tree)
                if isinstance(n, ast.If)
                and any(isinstance(s, ast.Raise) for s in n.body)
            ]
            test_funcs = [
                n.name
                for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
            ]
            test_calls = [
                n
                for n in ast.walk(tree)
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") in test_funcs
            ]

            explicit_checks = len(assert_nodes) + len(raise_nodes) + len(test_calls)
            if explicit_checks > 0:
                if returncode == 0:
                    return explicit_checks, explicit_checks
                else:
                    return explicit_checks, 0

        return None

    def get_metrics(self) -> dict[str, Any]:
        """
        Compute final objective metrics for Scorecard submission.
        """
        # Determine build_passed
        build_passed: bool | None = None
        if self.python_files_written or self.python_code_executed:
            build_passed = len(self.syntax_errors) == 0
            if build_passed and os.path.isdir(self.workspace_dir):
                for file_name in os.listdir(self.workspace_dir):
                    if file_name.endswith(".py"):
                        full_path = os.path.join(self.workspace_dir, file_name)
                        try:
                            with open(full_path, "r", encoding="utf-8") as f:
                                ast.parse(f.read())
                        except (SyntaxError, IndentationError):
                            build_passed = False
                            break

        # Determine tests_total and tests_passed
        tests_total: int | None = None
        tests_passed: int | None = None
        if self.test_runs:
            latest_total, latest_passed = self.test_runs[-1]
            if latest_total > 0:
                tests_total = latest_total
                tests_passed = latest_passed

        return {
            "build_passed": build_passed,
            "tests_total": tests_total,
            "tests_passed": tests_passed,
        }
