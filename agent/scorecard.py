# scorecard.py
# Integration layer for reporting completed agent sessions to the Agent Quality Scorecard.

import json
import urllib.error
import urllib.request
from typing import Any

from config import SCORECARD_URL


def report_session_to_scorecard(session_data: dict[str, Any], url: str = SCORECARD_URL) -> dict[str, Any] | None:
    """
    Send a completed agent session record to the Scorecard API.

    Expected fields in session_data (matches C:\\Aiyatri SessionCreate model):
        - task (str, required)
        - status (str, required: "completed", "partial", or "failed")
        - duration_seconds (int | None)
        - tool_calls (int | None)
        - errors (int | None)
        - tokens (int | None)
        - final_response (str | None)
        - tests_total (int | None, optional)
        - tests_passed (int | None, optional)
        - build_passed (bool | None, optional)

    If the Scorecard API is unreachable or returns an error, the error is caught
    and logged gracefully without raising an exception.
    """
    payload_bytes = json.dumps(session_data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload_bytes,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status in (200, 201):
                body = response.read().decode("utf-8")
                data = json.loads(body)
                print("\n[SCORECARD]")
                print("Session submitted successfully")
                score = data.get("success_score")
                status = data.get("status")
                sid = data.get("session_id")
                if score is not None and status is not None:
                    print(f"Score: {score}/100 ({status}) | ID: {sid}")
                return data
            else:
                print("\n[SCORECARD]")
                print(f"Failed to submit session to Scorecard (HTTP {response.status})")
                return None
    except urllib.error.HTTPError as exc:
        print("\n[SCORECARD]")
        try:
            err_detail = exc.read().decode("utf-8")
        except Exception:
            err_detail = str(exc)
        print(f"Failed to submit session to Scorecard (HTTP {exc.code}): {err_detail}")
        return None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        print("\n[SCORECARD]")
        print(f"Failed to submit session to Scorecard: server unavailable ({exc})")
        return None
    except Exception as exc:
        print("\n[SCORECARD]")
        print(f"Failed to submit session to Scorecard: unexpected error ({exc})")
        return None
