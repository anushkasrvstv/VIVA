import asyncio
import os
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.agent import planner
from app.agent.llm import call_openai_json
from app.agent import mock_responses
from app.logging_config import get_logger
from app.agent.prompts import (
    SYSTEM_PROMPT,
    build_evaluate_prompt,
    build_question_prompt,
)
from app.agent.report import generate_report
from app.data_loader import get_day
from app.models import Difficulty, Progress, Question, Status

MOCK_LLM_ENV = "MOCK_LLM"
MIN_QUESTIONS_REQUIRED = 8
MIN_DAYS_REQUIRED = 4

logger = get_logger("orchestrator")

_VALID_DIFFICULTIES = {"recall", "applied", "systems-thinking"}

_fixture_cache: Optional[Dict[str, Any]] = None


def _mock_enabled() -> bool:
    """True when MOCK_LLM=1 so the app can run demos without an API key."""
    return os.getenv(MOCK_LLM_ENV) == "1"


def _load_fixture() -> Dict[str, Any]:
    """Loads the canned MOCK_LLM responses from app.agent.mock_responses."""
    global _fixture_cache
    if _fixture_cache is None:
        _fixture_cache = {
            "questions": mock_responses.QUESTIONS,
            "evaluation": mock_responses.EVALUATIONS,
            "report": mock_responses.REPORT,
        }
    return _fixture_cache


def build_progress(questions_asked: int, distinct_days_covered: int) -> Progress:
    """Builds the Progress model reported to the API client."""
    return Progress(
        questions_asked=questions_asked,
        distinct_days_covered=distinct_days_covered,
        min_questions_required=MIN_QUESTIONS_REQUIRED,
        min_days_required=MIN_DAYS_REQUIRED,
    )


def _topic_for_day(curriculum: Any, day: int) -> str:
    day_obj = get_day(curriculum, day)
    return (day_obj or {}).get("title", f"Day {day}")


async def _call_llm_json(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Runs the blocking OpenAI call off the event loop."""
    return await asyncio.to_thread(call_openai_json, messages)


async def _llm_evaluate(
    question: str, answer: str, day_context: str, mock_index: int = 0
) -> Dict[str, Any]:
    if _mock_enabled():
        evaluations = _load_fixture()["evaluation"]
        if isinstance(evaluations, dict):
            return dict(evaluations)
        return dict(evaluations[mock_index % len(evaluations)])
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        build_evaluate_prompt(question, answer, day_context),
    ]
    return await _call_llm_json(messages)


async def _generate_question(
    candidate: Dict[str, Any],
    curriculum: Any,
    day: int,
    difficulty: str,
    is_follow_up: bool,
    last_qa: Optional[Dict[str, str]],
    progress: Optional[Progress],
    question_id: str,
    mock_index: int = 0,
) -> Question:
    day_context = planner.get_day_context(curriculum, day)

    if _mock_enabled():
        questions = _load_fixture()["questions"]
        raw = dict(questions[mock_index % len(questions)])
        # In mock mode the canned question fully determines the interview step,
        # including its day, difficulty, and follow-up flag.
        day = int(raw.get("day", day))
        difficulty = str(raw.get("difficulty", difficulty))
        is_follow_up = bool(raw.get("isFollowUp", is_follow_up))
    else:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            build_question_prompt(
                candidate,
                day,
                day_context,
                difficulty,
                is_follow_up,
                last_qa=last_qa,
                progress=progress,
            ),
        ]
        logger.info(
            "question_prompt_request question_id=%s day=%d difficulty=%s is_follow_up=%s",
            question_id,
            day,
            difficulty,
            is_follow_up,
        )
        raw = await _call_llm_json(messages)
        logger.info(
            "question_llm_response question_id=%s day=%r topic=%r is_follow_up=%r difficulty=%r",
            question_id,
            raw.get("day"),
            raw.get("topic"),
            raw.get("isFollowUp"),
            raw.get("difficulty"),
        )
        # The model's "day" is advisory only. The orchestrator ALWAYS forces the
        # planner-selected day below; a model claiming a different day is logged.
        if raw.get("day") is not None:
            try:
                if int(raw["day"]) != day:
                    logger.warning(
                        "question_day_forced question_id=%s model_day=%s planner_day=%d",
                        question_id,
                        raw["day"],
                        day,
                    )
            except (TypeError, ValueError):
                logger.warning(
                    "question_day_invalid question_id=%s model_day=%r planner_day=%d",
                    question_id,
                    raw["day"],
                    day,
                )

    text = raw.get("text")
    if not text or not str(text).strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenAI returned a question with no text.",
        )

    title = _topic_for_day(curriculum, day)
    topic = raw.get("topic")
    if topic != title:
        topic = title

    # Integrity rule: day is ALWAYS the planner-selected day passed into this
    # function. raw["day"] is never trusted (it is only logged above), and
    # raw["topic"] is accepted only when it matches the curriculum title.
    day = int(day)

    return Question(
        question_id=question_id,
        text=str(text).strip(),
        topic=topic,
        day=day,
        is_follow_up=is_follow_up,
        difficulty=Difficulty(difficulty),
    )


async def _llm_report(
    turn_history: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Any:
    """Builds the final report (LLM in real mode, fixture/deterministic otherwise)."""
    return await generate_report(turn_history, candidate, curriculum)


def _next_difficulty(evaluation: Dict[str, Any], current: Optional[str]) -> str:
    nxt = evaluation.get("nextDifficulty")
    if nxt in _VALID_DIFFICULTIES:
        return nxt
    quality = evaluation.get("answerQuality") or "neutral"
    return planner.escalate_difficulty(current or "recall", quality)


async def start_interview(
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Tuple[Dict[str, Any], Question]:
    """
    Starts an interview: builds the plan and generates the first question.
    Returns (session_fields, first_question).
    """
    plan = planner.select_interview_plan(candidate)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No interview plan could be built for the candidate.",
        )

    first_day = plan[0]
    question = await _generate_question(
        candidate,
        curriculum,
        day=first_day,
        difficulty="recall",
        is_follow_up=False,
        last_qa=None,
        progress=None,
        question_id="q_001",
        mock_index=0,
    )

    session_fields = {
        "planned_days": plan,
        "current_question_id": "q_001",
        "question_counter": 1,
        "turn_history": [{"question": question.model_dump(by_alias=True)}],
        "questions_asked": {"q_001"},
        "days_covered": {first_day},
    }
    logger.info(
        "start candidate=%s question=%s day=%d topic=%r mode=%s",
        candidate.get("candidateId"),
        question.question_id,
        first_day,
        question.topic,
        "mock" if _mock_enabled() else "llm",
    )
    return session_fields, question


async def process_answer(
    session: Any,
    answer: str,
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Dict[str, Any]:
    """
    Processes one answer and returns the next interview response dict:
    session_id, status, question, progress, report.
    """
    if not session.turn_history:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Session has no active question to answer.",
        )

    last_turn = session.turn_history[-1]
    last_question = last_turn.get("question") or {}
    current_day = last_question.get("day")
    if current_day is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Current question is missing its day.",
        )

    # 1. Evaluate the answer with the LLM.
    day_context = planner.get_day_context(curriculum, current_day)
    evaluation = await _llm_evaluate(
        last_question.get("text", ""),
        answer,
        day_context,
        mock_index=len(session.turn_history) - 1,
    )

    # 2. Store the answer, evaluation, and evidence in turn_history.
    last_turn["answer"] = answer
    last_turn["evaluation"] = evaluation
    last_turn["evidence"] = evaluation.get("evidenceQuote", "")

    # 3. Track the day as covered.
    session.days_covered.add(current_day)

    logger.info(
        "answer session=%s question=%s day=%s topic=%r quality=%s answered=%d days=%d",
        session.session_id,
        last_question.get("questionId"),
        current_day,
        last_question.get("topic"),
        evaluation.get("answerQuality"),
        len(session.questions_asked),
        len(session.days_covered),
    )

    # 4. Decide the next action.
    should_follow = planner.should_follow_up(evaluation, session, current_day)
    completed_count = len(session.questions_asked)

    if (
        completed_count >= MIN_QUESTIONS_REQUIRED
        and len(session.days_covered) >= MIN_DAYS_REQUIRED
        and (not should_follow or completed_count >= MIN_QUESTIONS_REQUIRED + 1)
    ):
        report = await _llm_report(session.turn_history, candidate, curriculum)
        session.report = report
        session.status = Status.COMPLETE
        signal = (
            getattr(report, "readiness_signal", None)
            or (report.get("readinessSignal") if isinstance(report, dict) else None)
        )
        logger.info(
            "complete session=%s questions=%d days=%d readiness=%s",
            session.session_id,
            completed_count,
            len(session.days_covered),
            signal,
        )
        return {
            "session_id": session.session_id,
            "status": session.status,
            "question": None,
            "progress": build_progress(completed_count, len(session.days_covered)),
            "report": report,
        }

    if should_follow:
        next_day = current_day
        next_is_follow_up = True
        next_difficulty = _next_difficulty(evaluation, last_question.get("difficulty"))
        last_qa = {"question": last_question.get("text", ""), "answer": answer}
    else:
        next_day = planner.pick_next_day(session)
        next_is_follow_up = False
        next_difficulty = "recall"
        last_qa = None

    # 5-6. Generate the next question and advance the question counter.
    session.question_counter += 1
    next_question_id = f"q_{session.question_counter:03d}"

    next_question = await _generate_question(
        candidate,
        curriculum,
        day=next_day,
        difficulty=next_difficulty,
        is_follow_up=next_is_follow_up,
        last_qa=last_qa,
        progress=build_progress(completed_count + 1, len(session.days_covered)),
        question_id=next_question_id,
        mock_index=completed_count,
    )

    # 7. Persist the new pending question (questionsAsked = completed Q&A + 1).
    session.current_question_id = next_question_id
    session.questions_asked.add(next_question_id)
    session.turn_history.append({"question": next_question.model_dump(by_alias=True)})

    logger.info(
        "next session=%s question=%s day=%d topic=%r follow_up=%s",
        session.session_id,
        next_question_id,
        next_question.day,
        next_question.topic,
        next_is_follow_up,
    )

    return {
        "session_id": session.session_id,
        "status": session.status,
        "question": next_question,
        "progress": build_progress(len(session.questions_asked), len(session.days_covered)),
        "report": None,
    }
