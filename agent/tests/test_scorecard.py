"""
tests/test_scorecard.py
Unit tests for the scorecard reporting client.
"""

import sys
import os
import unittest
from unittest.mock import patch, MagicMock
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from scorecard import report_session_to_scorecard


class TestScorecardIntegration(unittest.TestCase):
    def test_successful_submission(self):
        fake_response = MagicMock()
        fake_response.status = 201
        fake_response.read.return_value = (
            b'{"session_id": "session_test123", "success_score": 90, "status": "SUCCESS"}'
        )
        fake_response.__enter__.return_value = fake_response

        with patch("urllib.request.urlopen", return_value=fake_response):
            session_data = {
                "task": "Test session",
                "status": "completed",
                "duration_seconds": 10,
                "tool_calls": 2,
                "errors": 0,
                "tokens": 150,
                "final_response": "Done",
            }
            res = report_session_to_scorecard(session_data, url="http://127.0.0.1:8000/api/sessions")
            self.assertIsNotNone(res)
            self.assertEqual(res["session_id"], "session_test123")
            self.assertEqual(res["success_score"], 90)

    def test_scorecard_server_offline_graceful_handling(self):
        # Point to an unused local port to simulate offline server
        session_data = {
            "task": "Offline test",
            "status": "completed",
            "duration_seconds": 1,
            "tool_calls": 0,
            "errors": 0,
            "tokens": None,
            "final_response": "Test offline",
        }
        res = report_session_to_scorecard(session_data, url="http://127.0.0.1:59999/api/sessions")
        self.assertIsNone(res, "Should return None and not raise when server is unreachable")

    def test_scorecard_http_error_graceful_handling(self):
        err = urllib.error.HTTPError(
            url="http://127.0.0.1:8000/api/sessions",
            code=422,
            msg="Unprocessable Entity",
            hdrs={},
            fp=MagicMock(read=lambda: b'{"detail": "Validation error"}')
        )
        with patch("urllib.request.urlopen", side_effect=err):
            session_data = {
                "task": "Bad payload test",
                "status": "completed",
            }
            res = report_session_to_scorecard(session_data, url="http://127.0.0.1:8000/api/sessions")
            self.assertIsNone(res, "Should return None and not raise on HTTP error")


if __name__ == "__main__":
    unittest.main()
