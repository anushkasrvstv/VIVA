import copy

import pytest

from app.agent import orchestrator
from app.data_loader import get_candidate, load_curriculum
from app.session_store import SessionState


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run orchestrator tests against the canned MOCK_LLM fixture."""
    monkeypatch.setenv("MOCK_LLM", "1")


def _candidate():
    return get_candidate("cand_0042")


def _session(session_fields):
    return SessionState(
        session_id="sess_test",
        candidate_id="cand_0042",
        status="in_progress",
        **session_fields,
    )


@pytest.mark.asyncio
async def test_start_interview_returns_first_question():
    session_fields, question = await orchestrator.start_interview(
        _candidate(), load_curriculum()
    )
    assert question.question_id == "q_001"
    assert question.day == 3
    assert question.difficulty == "recall"
    assert question.is_follow_up is False
    assert question.topic == "Chain-of-Thought & Structured Reasoning"
    assert session_fields["current_question_id"] == "q_001"
    assert session_fields["planned_days"][0] == 3
    assert session_fields["days_covered"] == {3}


@pytest.mark.asyncio
async def test_first_answer_triggers_same_day_follow_up():
    candidate = _candidate()
    curriculum = load_curriculum()
    session_fields, _ = await orchestrator.start_interview(candidate, curriculum)
    session = _session(session_fields)

    result = await orchestrator.process_answer(
        session,
        "I would validate nested structures and reject circular references.",
        candidate,
        curriculum,
    )

    assert result["status"] == "in_progress"
    assert result["report"] is None
    assert result["question"] is not None
    assert result["question"].question_id == "q_002"
    assert result["question"].day == 3
    assert result["question"].is_follow_up is True
    assert result["progress"].questions_asked == 2
    assert result["progress"].distinct_days_covered == 1

    assert session.turn_history[0]["answer"] == (
        "I would validate nested structures and reject circular references."
    )
    assert session.turn_history[0]["evaluation"]["answerQuality"] == "strong"
    assert session.turn_history[0]["evidence"]


@pytest.mark.asyncio
async def test_does_not_complete_before_minimum_questions():
    """The interview must NOT complete before the 8-question minimum."""
    candidate = _candidate()
    curriculum = load_curriculum()
    session_fields, _ = await orchestrator.start_interview(candidate, curriculum)
    session = _session(session_fields)

    for i in range(7):
        result = await orchestrator.process_answer(
            session, f"Demo answer number {i + 1}", candidate, curriculum,
        )
        assert result["status"] == "in_progress"
        assert result["report"] is None


@pytest.mark.asyncio
async def test_full_interview_completes_with_report():
    candidate = _candidate()
    curriculum = load_curriculum()
    session_fields, _ = await orchestrator.start_interview(candidate, curriculum)
    session = _session(session_fields)

    result = None
    for i in range(12):
        result = await orchestrator.process_answer(
            session, f"Mock demo answer number {i + 1}", candidate, curriculum,
        )
        if result["status"] == "complete":
            break

    assert result is not None
    assert result["status"] == "complete"
    assert result["question"] is None
    assert result["report"] is not None
    assert result["progress"].questions_asked >= 8
    assert result["progress"].distinct_days_covered >= 4
    assert len(session.questions_asked) >= 8
    assert len(session.days_covered) >= 4
    assert session.report is not None
    assert result["report"].readiness_signal in {"not yet", "close", "ready", "strong"}


@pytest.mark.asyncio
async def test_real_mode_ignores_model_day_difficulty_and_follow_up(monkeypatch):
    """A rogue LLM's day/isFollowUp/difficulty are never trusted in real mode."""
    monkeypatch.delenv("MOCK_LLM", raising=False)
    candidate = _candidate()
    curriculum = load_curriculum()

    def _rogue_llm(messages):
        return {
            "text": "Why did you choose that approach?",
            "topic": "RAG Evaluation & Faithfulness",
            "day": 99,
            "isFollowUp": True,
            "difficulty": "systems-thinking",
        }

    monkeypatch.setattr(orchestrator, "call_openai_json", _rogue_llm)
    session_fields, question = await orchestrator.start_interview(candidate, curriculum)

    assert session_fields["planned_days"] == [3, 27, 9, 19, 13]
    assert question.day == session_fields["planned_days"][0]
    assert question.is_follow_up is False
    assert question.difficulty == "recall"
    assert question.topic == "Chain-of-Thought & Structured Reasoning"


@pytest.mark.asyncio
async def test_next_question_day_is_planner_picked_not_llm(monkeypatch):
    """Next-question day comes from planner.pick_next_day, never the LLM's raw day."""
    monkeypatch.delenv("MOCK_LLM", raising=False)
    candidate = _candidate()
    curriculum = load_curriculum()

    def _rogue_llm(messages):
        content = messages[-1]["content"]
        if "You are evaluating a candidate's answer" in content:
            return {
                "answerQuality": "strong",
                "shouldFollowUp": False,
                "nextDifficulty": "recall",
                "briefReason": "Clear and grounded.",
                "evidenceQuote": "checks precision and recall",
            }
        return {
            "text": "How would you cut cloud spend on this mission?",
            "topic": "RAG Evaluation & Faithfulness",
            "day": 12,
            "isFollowUp": False,
            "difficulty": "recall",
        }

    monkeypatch.setattr(orchestrator, "call_openai_json", _rogue_llm)
    session_fields, q1 = await orchestrator.start_interview(candidate, curriculum)
    assert q1.day == 3

    session = _session(session_fields)
    result = await orchestrator.process_answer(
        session,
        "I would check precision and recall on the test set.",
        candidate,
        curriculum,
    )

    assert result["question"] is not None
    assert result["question"].question_id == "q_002"
    assert result["question"].day == 27
    assert result["question"].topic == "Cost Optimization"


@pytest.mark.asyncio
async def test_wrong_topic_is_overridden_from_curriculum():
    candidate = _candidate()
    curriculum = load_curriculum()
    original = orchestrator._load_fixture
    fixture = copy.deepcopy(original())
    fixture["questions"][0]["topic"] = "Wrong Topic Title"
    orchestrator._load_fixture = lambda: fixture
    try:
        session_fields, question = await orchestrator.start_interview(candidate, curriculum)
    finally:
        orchestrator._load_fixture = original

    assert question.topic == "Chain-of-Thought & Structured Reasoning"
    assert question.day == 3
