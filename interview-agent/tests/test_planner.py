from app.agent import planner
from app.data_loader import get_candidate, get_day, load_curriculum
from app.session_store import SessionState


def _candidate():
    return get_candidate("cand_0042")


def test_plan_contains_expected_days():
    """cand_0042's plan must include highest, lowest, gap and day 13."""
    plan = planner.select_interview_plan(_candidate())
    assert 3 in plan
    assert 27 in plan
    assert 19 in plan
    assert 13 in plan


def test_plan_length_at_least_four():
    """The plan must always contain at least 4 days."""
    plan = planner.select_interview_plan(_candidate())
    assert len(plan) >= 4


def test_plan_order_signal_driven():
    """highest scoring day leads, lowest follows, then gaps."""
    plan = planner.select_interview_plan(_candidate())
    assert plan[:2] == [3, 27]
    assert plan[2:4] == [9, 19]


def test_day3_title():
    """Day 3's title must be 'Chain-of-Thought & Structured Reasoning'."""
    curriculum = load_curriculum()
    assert get_day(curriculum, 3)["title"] == "Chain-of-Thought & Structured Reasoning"


def test_get_day_context_contains_day_fields():
    """Day context string includes title, objectives, tools, and mission."""
    curriculum = load_curriculum()
    context = planner.get_day_context(curriculum, 3)
    assert "Chain-of-Thought & Structured Reasoning" in context
    assert "Learning Objectives" in context
    assert "Tools" in context
    assert "Mission" in context
    assert "Day 3" in context


def test_get_day_context_unknown_day():
    curriculum = load_curriculum()
    assert "unknown" in planner.get_day_context(curriculum, 999)


def _session(planned_days=None, days_covered=None, turn_history=None):
    return SessionState(
        session_id="sess_test",
        candidate_id="cand_0042",
        status="in_progress",
        current_question_id="q_001",
        planned_days=planned_days or [3, 27, 9, 19, 13],
        days_covered=set(days_covered or []),
        turn_history=turn_history or [],
    )


def test_pick_next_day_returns_first_uncovered():
    session = _session(days_covered={3})
    assert planner.pick_next_day(session) == 27


def test_pick_next_day_falls_back_to_fewest_asked():
    session = _session(days_covered={3, 27, 9, 19, 13})
    assert planner.pick_next_day(session) == 3


def test_should_follow_up_below_two_consecutive():
    session = _session(turn_history=[{"question": {"day": 3}}])
    assert planner.should_follow_up("strong", session, 3) is True
    assert planner.should_follow_up("neutral", session, 3) is True


def test_should_not_follow_up_after_two_consecutive():
    session = _session(turn_history=[
        {"question": {"day": 3}},
        {"question": {"day": 3}},
    ])
    assert planner.should_follow_up("weak", session, 3) is False
    assert planner.should_follow_up("strong", session, 3) is False


def test_escalate_difficulty():
    assert planner.escalate_difficulty("recall", "weak") == "recall"
    assert planner.escalate_difficulty("recall", "neutral") == "applied"
    assert planner.escalate_difficulty("recall", "strong") == "applied"
    assert planner.escalate_difficulty("applied", "strong") == "systems-thinking"
    assert planner.escalate_difficulty("systems-thinking", "strong") == "systems-thinking"
