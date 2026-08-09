import pytest
import pytest_asyncio
import httpx
from httpx import ASGITransport

from app.main import app

BASE_URL = "http://test"


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run contract tests against the canned MOCK_LLM fixture (no API key needed)."""
    monkeypatch.setenv("MOCK_LLM", "1")


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        yield c


async def _start(client, candidate_id="cand_0042"):
    response = await client.post("/interview/start", json={"candidateId": candidate_id})
    assert response.status_code == 200
    return response.json()


@pytest.mark.asyncio
async def test_health_ok(client):
    """GET /health returns 200 and {'status': 'ok'}."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_start_missing_candidate_400(client):
    """POST /interview/start with no candidateId returns 400."""
    response = await client.post("/interview/start", json={})
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_start_unknown_candidate_404(client):
    """POST /interview/start with cand_9999 returns 404."""
    response = await client.post("/interview/start", json={"candidateId": "cand_9999"})
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_start_valid_candidate(client):
    """POST /interview/start with cand_0042 returns q_001, day 3, progress 1, camelCase keys."""
    data = await _start(client)

    assert "sessionId" in data
    assert "session_id" not in data

    question = data["question"]
    assert question["questionId"] == "q_001"
    assert question["day"] == 3

    assert data["progress"]["questionsAsked"] == 1


@pytest.mark.asyncio
async def test_answer_wrong_question_id_400(client):
    """POST /interview/answer with a mismatched questionId returns 400."""
    data = await _start(client)
    session_id = data["sessionId"]

    response = await client.post(
        "/interview/answer",
        json={"sessionId": session_id, "questionId": "q_wrong", "answer": "Some answer."},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_answer_empty_422(client):
    """POST /interview/answer with an empty/whitespace answer returns 422."""
    data = await _start(client)
    session_id = data["sessionId"]

    response = await client.post(
        "/interview/answer",
        json={"sessionId": session_id, "questionId": "q_001", "answer": "   "},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_answer_too_long_422(client):
    """POST /interview/answer with >4000 chars returns 422."""
    data = await _start(client)
    session_id = data["sessionId"]

    response = await client.post(
        "/interview/answer",
        json={"sessionId": session_id, "questionId": "q_001", "answer": "A" * 4001},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_answer_valid_returns_follow_up(client):
    """POST /interview/answer with a valid answer returns q_002 with isFollowUp true."""
    data = await _start(client)
    session_id = data["sessionId"]

    response = await client.post(
        "/interview/answer",
        json={
            "sessionId": session_id,
            "questionId": "q_001",
            "answer": "I would use $ref for nesting and a visited set to prevent circular references.",
        },
    )
    assert response.status_code == 200
    body = response.json()

    assert body["sessionId"] == session_id
    assert body["question"]["questionId"] == "q_002"
    assert body["question"]["isFollowUp"] is True


@pytest.mark.asyncio
async def test_report_mid_session(client):
    """GET /interview/{sessionId}/report mid-session returns in_progress and report null."""
    data = await _start(client)
    session_id = data["sessionId"]

    response = await client.get(f"/interview/{session_id}/report")
    assert response.status_code == 200
    body = response.json()

    assert body["sessionId"] == session_id
    assert "session_id" not in body
    assert body["status"] == "in_progress"
    assert body["report"] is None


@pytest.mark.asyncio
async def test_answer_unknown_session_404(client):
    """POST /interview/answer on a nonexistent session returns 404."""
    response = await client.post(
        "/interview/answer",
        json={"sessionId": "sess_unknown", "questionId": "q_001", "answer": "Some answer."},
    )
    assert response.status_code == 404
