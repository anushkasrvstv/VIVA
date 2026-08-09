"""Frontend chat adapter for Person B's React app (Viva).

The required REST API is unchanged (`/interview/start`, `/interview/answer`,
`/interview/{sessionId}/report`, `/health`). This router bridges the frontend's
chat protocol onto the existing orchestrator:

    GET  /api/candidates  -> {"candidates": [...]}  (frontend Candidate shape)
    POST /api/interview   -> {"reply", "done", "feedback"?, "meta"?}

Chat request shapes (frontend tech spec):
    Start  : {sessionId, candidate: {member: {id, name}, ...}}
    Answer : {sessionId, message}
    Wrapup : {sessionId, action: "wrap_up"}
"""

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.agent import orchestrator
from app.data_loader import get_candidate, get_day, load_curriculum
from app.models import CamelCaseModel, Status
from app.session_store import SessionState, session_store

router = APIRouter()

# The backend ships one rich candidate profile (cand_0042). Any frontend member
# id that is not itself a backend candidate id is resolved to this default so
# the interview stays grounded in real curriculum/daily-progress data.
DEFAULT_BACKEND_CANDIDATE_ID = "cand_0042"

MIN_QUESTIONS_REQUIRED = orchestrator.MIN_QUESTIONS_REQUIRED
MIN_DAYS_REQUIRED = orchestrator.MIN_DAYS_REQUIRED

# Frontend chat session id -> backend session bookkeeping.
_frontend_sessions: Dict[str, Dict[str, str]] = {}


class ChatCandidateMember(CamelCaseModel):
    id: Optional[str] = None
    name: Optional[str] = None


class ChatCandidate(CamelCaseModel):
    member: Optional[ChatCandidateMember] = None


class ChatRequest(CamelCaseModel):
    session_id: Optional[str] = None
    candidate: Optional[ChatCandidate] = None
    message: Optional[str] = None
    action: Optional[str] = None


def _as_dict(obj: Any) -> Dict[str, Any]:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(by_alias=True)
    return obj or {}


def _day_title(curriculum: Any, day: int) -> str:
    day_obj = get_day(curriculum, day)
    return (day_obj or {}).get("title", f"Day {day}")


def _difficulty_label(difficulty: Optional[str]) -> str:
    return {
        "recall": "Easy",
        "applied": "Medium",
        "systems-thinking": "Hard",
    }.get(difficulty, "Medium")


def _resolve_backend_candidate(frontend_id: Optional[str]) -> str:
    if frontend_id and get_candidate(frontend_id):
        return frontend_id
    return DEFAULT_BACKEND_CANDIDATE_ID


def _coverage(session: SessionState) -> Dict[str, Any]:
    questions = len(session.questions_asked)
    days = len(session.days_covered)
    blockers: List[str] = []
    if questions < MIN_QUESTIONS_REQUIRED:
        blockers.append(f"{questions} of {MIN_QUESTIONS_REQUIRED} minimum questions asked")
    if days < MIN_DAYS_REQUIRED:
        blockers.append(f"{days} of {MIN_DAYS_REQUIRED} curriculum days covered")
    return {
        "questionsAsked": questions,
        "minQuestions": MIN_QUESTIONS_REQUIRED,
        "daysCovered": days,
        "minDays": MIN_DAYS_REQUIRED,
        "canWrapUp": not blockers,
        "blockers": blockers if blockers else None,
    }


def _build_meta(
    session: SessionState,
    question: Optional[Any],
    curriculum: Any,
) -> Dict[str, Any]:
    current = _as_dict(question)
    if not current:
        last_turn = session.turn_history[-1] if session.turn_history else {}
        current = _as_dict(last_turn.get("question"))

    day = current.get("day")
    title = _day_title(curriculum, day) if day is not None else None
    is_follow_up = bool(current.get("isFollowUp"))
    difficulty = current.get("difficulty")

    meta: Dict[str, Any] = {
        "curriculumDay": day,
        "dayTitle": title,
        "questionNumber": len(session.questions_asked),
        "coverage": _coverage(session),
        "coverageDays": sorted(session.days_covered),
    }

    if day is not None:
        day_obj = get_day(curriculum, day)
        if day_obj:
            meta["deepDive"] = {
                "day": day,
                "title": day_obj.get("title") or title,
                "tools": day_obj.get("tools") or [],
                "objectives": day_obj.get("learningObjectives") or day_obj.get("objectives") or [],
            }
        reason = (
            "Follow-up grounded in your previous answer"
            if is_follow_up
            else "Planned curriculum topic from the interview plan"
        )
        meta["interviewerInsight"] = {
            "topic": title or f"Day {day}",
            "reason": reason,
            "signal": "Partial",
            "difficulty": _difficulty_label(difficulty),
            "questionType": "Why" if is_follow_up else "Implementation",
        }

    return meta


def _build_feedback(report: Dict[str, Any]) -> Dict[str, Any]:
    strengths = [
        {
            "point": f"Solid grasp of {s['topic']} (Day {s['day']}).",
            "day": s["day"],
            "quote": s["evidence"],
        }
        for s in report.get("strengths", [])
    ]
    gaps = [
        {
            "point": f"Growth area — {g['topic']} (Day {g['day']}). {g['suggestedNextStep']}",
            "day": g["day"],
            "quote": g["evidence"],
        }
        for g in report.get("growthAreas", [])
    ]

    depth_map = {
        "not_touched": "untouched",
        "recall": "recall",
        "applied": "applied",
        "systems-thinking": "systems",
    }
    knowledge_map = {
        "recall": "Weak",
        "applied": "Partial",
        "systems-thinking": "Strong",
    }

    day_depth = [{"day": i + 1, "depth": "untouched"} for i in range(31)]
    topic_signals: List[Dict[str, Any]] = []
    covered_days: List[int] = []
    for entry in report.get("coverageMap", []):
        d = entry["day"]
        if d not in covered_days:
            covered_days.append(d)
        day_depth[d - 1]["depth"] = depth_map.get(entry.get("depthReached"), "applied")
        topic_signals.append(
            {
                "topic": (entry.get("topicsCovered") or [f"Day {d}"])[0],
                "day": d,
                "knowledge": knowledge_map.get(entry.get("depthReached"), "Partial"),
                "confidence": "Medium",
            }
        )

    readiness = {
        "not yet": "needs-work",
        "close": "developing",
        "ready": "ready",
        "strong": "strong",
    }.get(report.get("readinessSignal"), "developing")

    next_steps = [
        g["suggestedNextStep"]
        for g in report.get("growthAreas", [])
        if g.get("suggestedNextStep")
    ]
    if not next_steps:
        next_steps = [
            "Revisit the growth areas above and re-attempt the corresponding missions."
        ]

    return {
        "summary": report.get("overallSummary", ""),
        "strengths": [s["point"] for s in strengths],
        "gaps": [g["point"] for g in gaps],
        "next": next_steps,
        "readiness": readiness,
        "coverageDays": sorted(covered_days),
        "strengthDetails": strengths,
        "gapDetails": gaps,
        "dayDepth": day_depth,
        "topicSignals": topic_signals,
    }


def _frontend_candidate(candidate: Dict[str, Any], curriculum: Any) -> Dict[str, Any]:
    missions: List[Dict[str, Any]] = []
    for entry in candidate.get("dailyProgress") or []:
        day = entry["day"]
        day_obj = get_day(curriculum, day)
        missions.append(
            {
                "day": day,
                "title": (day_obj or {}).get("title", f"Day {day}"),
                "passed": entry.get("status") in ("completed", "attempted"),
                "attempts": entry.get("attempts") or 0,
                "skipped": entry.get("status") == "skipped",
            }
        )
    completed = [m for m in (candidate.get("dailyProgress") or []) if m.get("status") == "completed"]
    first_try = [m for m in completed if (m.get("attempts") or 0) <= 1]
    return {
        "member": {
            "id": candidate["candidateId"],
            "name": candidate.get("name", "Candidate"),
            "jobRole": candidate.get("jobRole", "AI Cohort Candidate"),
            "yearsExperience": candidate.get("yearsExperience", 0),
            "education": candidate.get("education", "The AI Cohort"),
            "status": "COMPLETED",
        },
        "missions": missions,
        "signals": {
            "commitDays": candidate.get("currentDay", len(completed)),
            "missionsCompleted": len(completed),
            "missionsFirstTry": len(first_try),
        },
    }


@router.get("/api/candidates", tags=["Frontend"])
def list_candidates():
    """Serves the backend candidate profiles in the frontend's Candidate shape."""
    curriculum = load_curriculum()
    candidate = get_candidate(DEFAULT_BACKEND_CANDIDATE_ID)
    if not candidate:
        return {"candidates": []}
    return {"candidates": [_frontend_candidate(candidate, curriculum)]}


@router.post("/api/interview", tags=["Frontend"])
async def chat_interview(payload: ChatRequest):
    """One chat endpoint covering start / answer / wrap-up (frontend tech spec)."""
    curriculum = load_curriculum()

    if payload.candidate is not None:
        return await _handle_start(payload, curriculum)

    frontend_session_id = (payload.session_id or "").strip()
    if not frontend_session_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session missing",
        )

    if payload.action == "wrap_up":
        return _handle_wrap_up(frontend_session_id, curriculum)

    return await _handle_answer(frontend_session_id, payload.message, curriculum)


async def _handle_start(payload: ChatRequest, curriculum: Any) -> Dict[str, Any]:
    member = payload.candidate.member if payload.candidate else None
    frontend_id = member.id if member else None
    name = (member.name if member else None) or "Candidate"

    candidate_id = _resolve_backend_candidate(frontend_id)
    candidate = get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID '{candidate_id}' not found.",
        )

    session_fields, question = await orchestrator.start_interview(candidate, curriculum)

    backend_session_id = f"sess_{uuid.uuid4().hex[:6]}"
    session = SessionState(
        session_id=backend_session_id,
        candidate_id=candidate_id,
        status=Status.IN_PROGRESS,
        current_question_id=session_fields["current_question_id"],
        question_counter=session_fields["question_counter"],
        turn_history=session_fields["turn_history"],
        planned_days=session_fields["planned_days"],
        questions_asked=session_fields["questions_asked"],
        days_covered=session_fields["days_covered"],
        report=None,
    )
    session_store.create(backend_session_id, session)
    _frontend_sessions[payload.session_id] = {
        "backend_session_id": backend_session_id,
        "candidate_id": candidate_id,
    }

    reply = (
        f"Welcome, {name}. I'll interview you on your AI Cohort work — "
        f"expect follow-ups, not a quiz. {question.text}"
    )
    return {
        "reply": reply,
        "done": False,
        "meta": _build_meta(session, question, curriculum),
    }


async def _handle_answer(
    frontend_session_id: str,
    message: Optional[str],
    curriculum: Any,
) -> Dict[str, Any]:
    reg = _frontend_sessions.get(frontend_session_id)
    if not reg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    backend_session_id = reg["backend_session_id"]
    session = session_store.get(backend_session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    if session.status == Status.COMPLETE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session is complete",
        )

    answer = (message or "").strip()
    if not answer or len(answer) > 4000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Answer cannot be empty or exceed 4000 characters.",
        )

    candidate = get_candidate(session.candidate_id)
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID '{session.candidate_id}' not found.",
        )

    result = await orchestrator.process_answer(session, answer, candidate, curriculum)
    session_store.update(backend_session_id, session)

    if session.status == Status.COMPLETE and result.get("report") is not None:
        report_dict = _as_dict(result["report"])
        return {
            "reply": (
                "That covers what I needed. Thanks for walking me through your "
                "cohort work — I have structured feedback ready for you."
            ),
            "done": True,
            "feedback": _build_feedback(report_dict),
            "meta": _build_meta(session, None, curriculum),
        }

    next_question = result["question"]
    return {
        "reply": next_question.text,
        "done": False,
        "meta": _build_meta(session, next_question, curriculum),
    }


def _handle_wrap_up(frontend_session_id: str, curriculum: Any) -> Dict[str, Any]:
    reg = _frontend_sessions.get(frontend_session_id)
    if not reg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    backend_session_id = reg["backend_session_id"]
    session = session_store.get(backend_session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    if session.status == Status.COMPLETE and session.report is not None:
        return {
            "reply": (
                "Understood — the interview already met the minimum coverage bar, "
                "so I've wrapped it up and structured the feedback for you."
            ),
            "done": True,
            "feedback": _build_feedback(_as_dict(session.report)),
            "meta": _build_meta(session, None, curriculum),
        }

    coverage = _coverage(session)
    if not coverage["blockers"]:
        return {
            "reply": (
                "We've hit the minimum coverage bar — answer the current question "
                "and I'll wrap up with structured feedback."
            ),
            "done": False,
            "meta": _build_meta(session, None, curriculum),
        }

    last_turn = session.turn_history[-1] if session.turn_history else {}
    current = _as_dict(last_turn.get("question"))
    day = current.get("day")
    parts = ["We're not ready to wrap up yet — feedback needs minimum coverage first."]
    if coverage["blockers"]:
        parts.append(f"Right now: {'; '.join(coverage['blockers'])}.")
    if day is not None:
        title = _day_title(curriculum, day)
        parts.append(
            f"Let's stay with Day {day} ({title}) — answer the open question above, "
            "or ask me to repeat it."
        )
    return {
        "reply": " ".join(parts),
        "done": False,
        "meta": _build_meta(session, None, curriculum),
    }
