import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run adapter tests against the canned MOCK_LLM fixture (no API key needed)."""
    monkeypatch.setenv("MOCK_LLM", "1")


def _start_payload():
    return {
        "sessionId": f"fe_{uuid.uuid4().hex[:8]}",
        "candidate": {
            "member": {"id": "CAND-001", "name": "Sarah Johnson"},
            "missions": [],
            "signals": {},
        },
    }


def test_chat_candidates_returns_frontend_shape():
    """GET /api/candidates returns the frontend Candidate shape with member/missions/signals."""
    response = client.get("/api/candidates")
    assert response.status_code == 200
    data = response.json()
    assert "candidates" in data
    assert len(data["candidates"]) >= 1

    candidate = data["candidates"][0]
    assert candidate["member"]["id"] == "cand_0042"
    assert candidate["member"]["name"] == "Priya Nair"
    assert len(candidate["missions"]) == 31
    assert candidate["missions"][2]["day"] == 3
    assert candidate["missions"][8]["skipped"] is True  # day 9
    assert candidate["signals"]["missionsCompleted"] > 0


def test_chat_start_returns_reply_and_meta():
    """Starting a chat interview returns reply + done=False + coverage meta."""
    payload = _start_payload()
    response = client.post("/api/interview", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["done"] is False
    assert isinstance(data["reply"], str) and data["reply"].strip()
    assert "Sarah Johnson" in data["reply"]

    meta = data["meta"]
    assert meta["curriculumDay"] == 3
    assert meta["dayTitle"] == "Chain-of-Thought & Structured Reasoning"
    assert meta["questionNumber"] == 1
    assert meta["coverage"]["questionsAsked"] == 1
    assert meta["coverage"]["minQuestions"] == 8
    assert meta["coverage"]["minDays"] == 4
    assert meta["coverage"]["canWrapUp"] is False
    assert meta["coverageDays"] == [3]
    assert meta["deepDive"]["day"] == 3
    assert meta["interviewerInsight"]["topic"] == "Chain-of-Thought & Structured Reasoning"


def test_chat_full_interview_completes_with_feedback():
    """Answering through the canned 8-question flow returns done=True + feedback."""
    start = _start_payload()
    resp = client.post("/api/interview", json=start)
    assert resp.status_code == 200
    session_id = start["sessionId"]

    result = None
    for i in range(12):
        result = client.post(
            "/api/interview",
            json={"sessionId": session_id, "message": f"Demo answer {i + 1}"},
        )
        assert result.status_code == 200
        if result.json()["done"]:
            break

    assert result is not None
    data = result.json()
    assert data["done"] is True

    feedback = data["feedback"]
    assert isinstance(feedback["summary"], str) and feedback["summary"]
    assert isinstance(feedback["strengths"], list) and feedback["strengths"]
    assert isinstance(feedback["gaps"], list) and feedback["gaps"]
    assert isinstance(feedback["next"], list) and feedback["next"]
    assert feedback["readiness"] in {"strong", "ready", "developing", "needs-work"}
    assert len(feedback["dayDepth"]) == 31
    assert len(feedback["coverageDays"]) >= 4
    assert feedback["strengthDetails"] and feedback["gapDetails"]

    meta = data["meta"]
    assert meta["coverage"]["canWrapUp"] is True
    assert meta["coverage"]["questionsAsked"] >= 8


def test_chat_wrap_up_blocked_before_minimums():
    """wrap_up before minimums returns a blocking reply (done=False, canWrapUp=False)."""
    start = _start_payload()
    resp = client.post("/api/interview", json=start)
    assert resp.status_code == 200
    session_id = start["sessionId"]

    result = client.post(
        "/api/interview",
        json={"sessionId": session_id, "action": "wrap_up"},
    )
    assert result.status_code == 200
    data = result.json()
    assert data["done"] is False
    assert "not ready to wrap up" in data["reply"]
    assert data["meta"]["coverage"]["canWrapUp"] is False
    assert data["meta"]["coverage"]["blockers"]


def test_chat_answer_unknown_session_returns_404():
    """An unknown frontend session id yields 404, not a malformed reply."""
    response = client.post(
        "/api/interview",
        json={"sessionId": "fe_missing", "message": "Hello"},
    )
    assert response.status_code == 404


def test_chat_answer_empty_message_returns_422():
    """Empty answers are rejected like the REST /interview/answer route."""
    start = _start_payload()
    resp = client.post("/api/interview", json=start)
    assert resp.status_code == 200
    session_id = start["sessionId"]

    response = client.post(
        "/api/interview",
        json={"sessionId": session_id, "message": "   "},
    )
    assert response.status_code == 422
