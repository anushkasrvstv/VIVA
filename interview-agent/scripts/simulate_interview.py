"""Runs a full canned (MOCK_LLM=1) interview against a running local server.

Usage:
    # server must be running in demo mode, e.g.:
    #   set MOCK_LLM=1
    #   uvicorn app.main:app --port 8000
    python scripts/simulate_interview.py [base_url] [candidate_id]

Prints each question's day/topic and finishes with the report readinessSignal.
"""

import json
import sys
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "http://localhost:8000"
DEFAULT_CANDIDATE = "cand_0042"
MAX_ANSWERS = 8


def _request(base: str, method: str, path: str, payload: dict | None = None) -> dict:
    url = f"{base}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code} from {method} {url}: {body}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Could not reach {url} ({exc.reason}).\n"
            "Start the server first in demo mode:\n"
            "  set MOCK_LLM=1\n"
            "  uvicorn app.main:app --port 8000"
        ) from exc


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE_URL
    candidate = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_CANDIDATE

    started = _request(base, "POST", "/interview/start", {"candidateId": candidate})
    session_id = started["sessionId"]
    print(f"session {session_id} started for {candidate}")

    question = started["question"]
    question_id = question["questionId"]

    for i in range(1, MAX_ANSWERS + 1):
        print(f"  answering {question_id}: day {question['day']} [{question['topic']}]")

        response = _request(
            base,
            "POST",
            "/interview/answer",
            {
                "sessionId": session_id,
                "questionId": question_id,
                "answer": f"Demo answer {i}.",
            },
        )

        if response.get("report"):
            print(f"  completed after {i} answers")
            _print_report(response["report"])
            return

        question = response["question"]
        question_id = question["questionId"]

    # Not complete after MAX_ANSWERS: fetch whatever report exists.
    report = _request(base, "GET", f"/interview/{session_id}/report")
    print(f"  session status: {report['status']}")
    if report.get("report"):
        _print_report(report["report"])
    else:
        raise SystemExit(
            f"Interview did not complete after {MAX_ANSWERS} answers "
            "(is the server running with MOCK_LLM=1?)."
        )


def _print_report(report: dict) -> None:
    print(f"  readinessSignal: {report['readinessSignal']}")
    print(f"  overallSummary: {report['overallSummary']}")


if __name__ == "__main__":
    main()
