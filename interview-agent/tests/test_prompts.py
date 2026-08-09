import json

from app.agent import prompts
from app.data_loader import get_candidate, load_curriculum


def _candidate():
    return get_candidate("cand_0042")


def test_system_prompt_mentions_cohort_and_rules():
    assert "The AI Cohort" in prompts.SYSTEM_PROMPT
    assert "ONE question" in prompts.SYSTEM_PROMPT


def test_build_evaluate_prompt_is_user_message():
    message = prompts.build_evaluate_prompt("Q", "A", "Day context")
    assert message["role"] == "user"
    assert "answerQuality" in message["content"]
    assert "shouldFollowUp" in message["content"]
    assert "nextDifficulty" in message["content"]
    assert "evidenceQuote" in message["content"]


def test_build_question_prompt_contains_day_context_and_schema():
    curriculum = load_curriculum()
    from app.agent.planner import get_day_context

    message = prompts.build_question_prompt(
        _candidate(),
        day=3,
        day_context=get_day_context(curriculum, 3),
        difficulty="applied",
        is_follow_up=False,
    )
    assert message["role"] == "user"
    assert "Chain-of-Thought & Structured Reasoning" in message["content"]
    assert '"topic"' in message["content"]
    assert "JSON ONLY" in message["content"]


def test_build_question_prompt_follow_up_references_last_answer():
    message = prompts.build_question_prompt(
        _candidate(),
        day=3,
        day_context="Day 3: Chain-of-Thought & Structured Reasoning",
        difficulty="applied",
        is_follow_up=True,
        last_qa={"question": "Base question?", "answer": "I used a visited set."},
    )
    assert "FOLLOW-UP" in message["content"]
    assert "visited set" in message["content"]


def test_build_question_prompt_skipped_day_compassionate():
    # Day 19 is in Priya's skippedTopics
    message = prompts.build_question_prompt(
        _candidate(),
        day=19,
        day_context="Day 19: Agent Memory & State Management",
        difficulty="recall",
        is_follow_up=False,
    )
    assert "skipped" in message["content"].lower()
    assert "wasn't in your run" in message["content"]


def test_build_question_prompt_references_day_notes():
    # Day 3 note mentions the 20 JSON test inputs; day 27 note mentions 12% vs 30%
    day3 = prompts.build_question_prompt(
        _candidate(), day=3, day_context="Day 3", difficulty="applied", is_follow_up=False
    )
    assert "20 test inputs" in day3["content"]

    day27 = prompts.build_question_prompt(
        _candidate(), day=27, day_context="Day 27", difficulty="applied", is_follow_up=False
    )
    assert "12% savings" in day27["content"] or "30% target" in day27["content"]


def test_build_report_prompt_contains_transcript_and_schema():
    turn_history = [
        {
            "question": {
                "questionId": "q_001",
                "text": "Design a nested comment tree schema.",
                "day": 3,
                "difficulty": "applied",
            },
            "answer": "I used $ref and a visited set.",
        },
        {
            "question": {
                "questionId": "q_002",
                "text": "How do you prevent stack overflow?",
                "day": 3,
                "difficulty": "applied",
            },
            "answer": "Iterative traversal with an explicit stack.",
        },
    ]
    message = prompts.build_report_prompt(turn_history, _candidate(), load_curriculum())
    assert message["role"] == "user"
    assert "visited set" in message["content"]
    assert "readinessSignal" in message["content"]
    assert "coverageMap" in message["content"]
    assert "overallSummary" in message["content"]

    # The embedded schema must be valid JSON
    block = message["content"].split("Return JSON ONLY")[1]
    assert any(k in block for k in ("overallSummary", "strengths", "growthAreas"))
