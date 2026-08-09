import pytest

from app.agent import orchestrator
from app.data_loader import get_candidate, load_curriculum
from app.session_store import SessionState


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run against the canned MOCK_LLM fixture."""
    monkeypatch.setenv("MOCK_LLM", "1")


def _candidate():
    return get_candidate("cand_0042")


def _session(session_fields):
    return SessionState(
        session_id="sess_log",
        candidate_id="cand_0042",
        status="in_progress",
        **session_fields,
    )


@pytest.mark.asyncio
async def test_start_interview_logs_first_question(caplog):
    with caplog.at_level("INFO", logger="app.orchestrator"):
        await orchestrator.start_interview(_candidate(), load_curriculum())
    assert "question=q_001" in caplog.text
    assert "day=3" in caplog.text
    assert "Chain-of-Thought & Structured Reasoning" in caplog.text


@pytest.mark.asyncio
async def test_turn_logs_day_and_topic_but_never_answer(caplog):
    fields, _ = await orchestrator.start_interview(_candidate(), load_curriculum())
    session = _session(fields)

    with caplog.at_level("INFO", logger="app.orchestrator"):
        await orchestrator.process_answer(
            session, "SECRET_ANSWER_CONTENT", _candidate(), load_curriculum()
        )

    assert "day=3" in caplog.text
    assert "Chain-of-Thought & Structured Reasoning" in caplog.text
    assert "SECRET_ANSWER_CONTENT" not in caplog.text
