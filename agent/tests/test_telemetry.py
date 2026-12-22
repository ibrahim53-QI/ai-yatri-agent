"""
tests/test_telemetry.py
Unit tests for the evaluation telemetry module.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from telemetry import TelemetryCollector


class TestTelemetryCollector(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.collector = TelemetryCollector(workspace_dir=self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_session_leaves_all_none(self):
        metrics = self.collector.get_metrics()
        self.assertIsNone(metrics["build_passed"])
        self.assertIsNone(metrics["tests_total"])
        self.assertIsNone(metrics["tests_passed"])

    def test_non_python_file_leaves_build_none(self):
        self.collector.record_file_written("notes.txt", "Some text")
        metrics = self.collector.get_metrics()
        self.assertIsNone(metrics["build_passed"])
        self.assertIsNone(metrics["tests_total"])
        self.assertIsNone(metrics["tests_passed"])

    def test_valid_python_file_build_passed(self):
        self.collector.record_file_written(
            "square.py", "def square(n):\n    return n * n\n"
        )
        metrics = self.collector.get_metrics()
        self.assertTrue(metrics["build_passed"])
        self.assertIsNone(metrics["tests_total"])
        self.assertIsNone(metrics["tests_passed"])

    def test_syntax_error_file_build_failed(self):
        self.collector.record_file_written("broken.py", "def bad_syntax(\n")
        metrics = self.collector.get_metrics()
        self.assertFalse(metrics["build_passed"])

    def test_ast_assertions_passing(self):
        code = "from square import square\nassert square(7) == 49\nprint('verified')\n"
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": code},
            observation="verified\n",
        )
        metrics = self.collector.get_metrics()
        self.assertTrue(metrics["build_passed"])
        self.assertEqual(metrics["tests_total"], 1)
        self.assertEqual(metrics["tests_passed"], 1)

    def test_ast_assertions_failing(self):
        code = "from square import square\nassert square(7) == 50\n"
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": code},
            observation="Traceback:\nAssertionError\n[exit code: 1]",
        )
        metrics = self.collector.get_metrics()
        self.assertTrue(metrics["build_passed"])
        self.assertEqual(metrics["tests_total"], 1)
        self.assertEqual(metrics["tests_passed"], 0)

    def test_multiple_assertions_passing(self):
        code = "assert 2 + 2 == 4\nassert 3 * 3 == 9\nassert 10 - 2 == 8\n"
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": code},
            observation="done\n",
        )
        metrics = self.collector.get_metrics()
        self.assertEqual(metrics["tests_total"], 3)
        self.assertEqual(metrics["tests_passed"], 3)

    def test_pytest_output_detection(self):
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": "pytest"},
            observation="==== 4 passed, 1 failed in 0.12s ====\n[exit code: 1]",
        )
        metrics = self.collector.get_metrics()
        self.assertEqual(metrics["tests_total"], 5)
        self.assertEqual(metrics["tests_passed"], 4)

    def test_unittest_output_detection(self):
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": "python -m unittest"},
            observation="Ran 3 tests in 0.005s\n\nOK\n",
        )
        metrics = self.collector.get_metrics()
        self.assertEqual(metrics["tests_total"], 3)
        self.assertEqual(metrics["tests_passed"], 3)

    def test_plain_code_leaves_tests_none(self):
        self.collector.record_execution(
            tool_name="run_python",
            args={"code": "print('Hello world')"},
            observation="Hello world\n",
        )
        metrics = self.collector.get_metrics()
        self.assertTrue(metrics["build_passed"])
        self.assertIsNone(metrics["tests_total"])
        self.assertIsNone(metrics["tests_passed"])


if __name__ == "__main__":
    unittest.main()
