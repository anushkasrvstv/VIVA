import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.session_store import session_store, SessionState
from app.models import Status

client = TestClient(app)

@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run route tests against the canned MOCK_LLM fixture (no API key needed)."""
    monkeypatch.setenv("MOCK_LLM", "1")

def test_health_check():
    """Verify that GET /health returns 200 and {'status': 'ok'}."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_start_interview_success():
    """Verify that POST /interview/start works with valid candidateId and returns camelCase keys."""
    payload = {"candidateId": "cand_0042"}
    response = client.post("/interview/start", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    
    # Assert top-level camelCase fields exist
    assert "sessionId" in data
    assert data["sessionId"].startswith("sess_")
    assert len(data["sessionId"]) == 11  # sess_ + 6 hex chars = 11 chars
    assert "candidateId" in data
    assert "status" in data
    assert "question" in data
    assert "progress" in data
    
    # Verify values
    assert data["candidateId"] == "cand_0042"
    assert data["status"] == "in_progress"
    
    # Verify nested question fields are camelCase
    question = data["question"]
    assert "questionId" in question
    assert "text" in question
    assert "topic" in question
    assert "day" in question
    assert "isFollowUp" in question
    assert "difficulty" in question
    
    assert question["questionId"] == "q_001"
    assert question["topic"] == "Chain-of-Thought & Structured Reasoning"
    assert question["day"] == 3
    assert question["difficulty"] == "recall"
    
    # Verify progress fields are camelCase
    progress = data["progress"]
    assert "questionsAsked" in progress
    assert "distinctDaysCovered" in progress
    assert "minQuestionsRequired" in progress
    assert "minDaysRequired" in progress
    
    assert progress["questionsAsked"] == 1
    assert progress["distinctDaysCovered"] == 1

def test_start_interview_missing_candidate():
    """Verify that POST /interview/start returns 400 Bad Request when candidateId is missing/empty."""
    # Test missing field
    response = client.post("/interview/start", json={})
    assert response.status_code == 400
    assert "missing candidateid" in response.json()["detail"].lower()
    
    # Test empty string field
    response = client.post("/interview/start", json={"candidateId": "   "})
    assert response.status_code == 400
    assert "missing candidateid" in response.json()["detail"].lower()

def test_start_interview_invalid_candidate():
    """Verify that POST /interview/start returns 404 for unknown candidateId."""
    payload = {"candidateId": "invalid_id"}
    response = client.post("/interview/start", json=payload)
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

def test_answer_interview_success():
    """Verify that POST /interview/answer returns the next hardcoded question (q_002) with isFollowUp=True."""
    # Start interview first to get a valid sessionId
    start_payload = {"candidateId": "cand_0042"}
    start_response = client.post("/interview/start", json=start_payload)
    assert start_response.status_code == 200
    session_id = start_response.json()["sessionId"]
    
    # Submit correct answer
    answer_payload = {
        "sessionId": session_id,
        "questionId": "q_001",
        "answer": "This is a valid answer explaining nested comment schemas."
    }
    response = client.post("/interview/answer", json=answer_payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["sessionId"] == session_id
    assert data["status"] == "in_progress"
    
    # Next question assertions (q_002 follow-up)
    question = data["question"]
    assert question["questionId"] == "q_002"
    assert question["isFollowUp"] is True
    assert question["day"] == 3
    
    # Progress assertions
    progress = data["progress"]
    assert progress["questionsAsked"] == 2
    assert progress["distinctDaysCovered"] == 1
    
    # Verify internal session store turn history updated
    session = session_store.get(session_id)
    assert session is not None
    assert len(session.turn_history) == 2
    assert session.turn_history[0]["answer"] == "This is a valid answer explaining nested comment schemas."

def test_answer_interview_missing_session():
    """Verify that POST /interview/answer returns 404 for missing sessionId."""
    payload = {
        "sessionId": "",
        "questionId": "q_001",
        "answer": "Answer here"
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 404
    assert "session missing" in response.json()["detail"].lower()

def test_answer_interview_invalid_session():
    """Verify that POST /interview/answer returns 404 for invalid sessionId."""
    payload = {
        "sessionId": "sess_nonexistent",
        "questionId": "q_001",
        "answer": "Answer here"
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 404
    assert "session not found" in response.json()["detail"].lower()

def test_answer_interview_complete_session():
    """Verify that POST /interview/answer returns 404 if status is complete."""
    # Create complete session directly in in-memory store
    session_id = "sess_complete"
    session = SessionState(
        session_id=session_id,
        candidate_id="cand_0042",
        status=Status.COMPLETE,
        current_question_id="q_001"
    )
    session_store.create(session_id, session)
    
    payload = {
        "sessionId": session_id,
        "questionId": "q_001",
        "answer": "Answer here"
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 404
    assert "session is complete" in response.json()["detail"].lower()

def test_answer_interview_question_mismatch():
    """Verify that POST /interview/answer returns 400 for questionId mismatch."""
    start_payload = {"candidateId": "cand_0042"}
    start_response = client.post("/interview/start", json=start_payload)
    session_id = start_response.json()["sessionId"]
    
    payload = {
        "sessionId": session_id,
        "questionId": "q_wrong_id",
        "answer": "Answer here"
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 400
    assert "questionid mismatch" in response.json()["detail"].lower()

def test_answer_interview_empty_answer():
    """Verify that POST /interview/answer returns 422 if answer is empty/whitespace."""
    start_payload = {"candidateId": "cand_0042"}
    start_response = client.post("/interview/start", json=start_payload)
    session_id = start_response.json()["sessionId"]
    
    # Whitespace answer
    payload = {
        "sessionId": session_id,
        "questionId": "q_001",
        "answer": "   "
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 422

def test_answer_interview_too_long_answer():
    """Verify that POST /interview/answer returns 422 if answer exceeds 4000 characters."""
    start_payload = {"candidateId": "cand_0042"}
    start_response = client.post("/interview/start", json=start_payload)
    session_id = start_response.json()["sessionId"]
    
    # 4001 char answer
    payload = {
        "sessionId": session_id,
        "questionId": "q_001",
        "answer": "A" * 4001
    }
    response = client.post("/interview/answer", json=payload)
    assert response.status_code == 422

def test_get_report_in_progress():
    """Verify that GET /interview/{sessionId}/report returns report=null if session is in_progress."""
    start_payload = {"candidateId": "cand_0042"}
    start_response = client.post("/interview/start", json=start_payload)
    session_id = start_response.json()["sessionId"]
    
    response = client.get(f"/interview/{session_id}/report")
    assert response.status_code == 200
    data = response.json()
    assert data["sessionId"] == session_id
    assert data["status"] == "in_progress"
    assert data["report"] is None

def test_get_report_not_found():
    """Verify that GET /interview/{sessionId}/report returns 404 if session doesn't exist."""
    response = client.get("/interview/sess_nonexistent/report")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
