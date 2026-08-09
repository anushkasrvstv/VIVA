import uuid
from fastapi import APIRouter, HTTPException, status
from app.models import (
    StartInterviewRequest,
    StartInterviewResponse,
    AnswerInterviewRequest,
    AnswerInterviewResponse,
    ReportResponse,
    Status,
)
from app.session_store import session_store, SessionState
from app.agent import orchestrator
from app.data_loader import get_candidate, load_curriculum

router = APIRouter()

@router.get("/health", tags=["System"])
def health_check():
    """
    Simple health check endpoint.
    """
    return {"status": "ok"}

@router.post(
    "/interview/start",
    response_model=StartInterviewResponse,
    status_code=status.HTTP_200_OK,
    tags=["Interview"]
)
async def start_interview(request: StartInterviewRequest):
    """
    Starts a new interview session for a candidate.

    Validations:
    - 400 Missing candidateId
    - 404 Unknown candidate
    """
    candidate_id = request.candidate_id
    if not candidate_id or not candidate_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing candidateId"
        )

    # Load candidate using the helper
    candidate = get_candidate(candidate_id)
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID '{candidate_id}' not found."
        )

    # Ask the orchestrator for the plan and first question
    curriculum = load_curriculum()
    session_fields, question = await orchestrator.start_interview(candidate, curriculum)

    # Generate session ID like sess_{6 hex chars}
    session_id = f"sess_{uuid.uuid4().hex[:6]}"

    # Initialize and store the session state
    session = SessionState(
        session_id=session_id,
        candidate_id=candidate_id,
        status=Status.IN_PROGRESS,
        current_question_id=session_fields["current_question_id"],
        question_counter=session_fields["question_counter"],
        turn_history=session_fields["turn_history"],
        planned_days=session_fields["planned_days"],
        questions_asked=session_fields["questions_asked"],
        days_covered=session_fields["days_covered"],
        report=None
    )
    session_store.create(session_id, session)

    progress = orchestrator.build_progress(
        len(session.questions_asked), len(session.days_covered)
    )

    return StartInterviewResponse(
        session_id=session_id,
        candidate_id=candidate_id,
        status=Status.IN_PROGRESS,
        question=question,
        progress=progress
    )

@router.post(
    "/interview/answer",
    response_model=AnswerInterviewResponse,
    status_code=status.HTTP_200_OK,
    tags=["Interview"]
)
async def answer_question(request: AnswerInterviewRequest):
    """
    Submits an answer to the current interview question.

    Validations:
    - 404 Session missing OR status complete
    - 400 questionId mismatch
    - 422 empty answer or len > 4000
    """
    # 404 session missing
    session_id = request.session_id
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session missing"
        )

    session = session_store.get(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )

    # 404 status complete
    if session.status == Status.COMPLETE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session is complete"
        )

    # 400 questionId mismatch
    if not request.question_id or request.question_id != session.current_question_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="questionId mismatch"
        )

    # 422 empty answer or len > 4000
    answer = request.answer
    if not answer or not answer.strip() or len(answer) > 4000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Answer cannot be empty or exceed 4000 characters."
        )

    candidate = get_candidate(session.candidate_id)
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Candidate with ID '{session.candidate_id}' not found."
        )

    curriculum = load_curriculum()
    result = await orchestrator.process_answer(session, answer, candidate, curriculum)
    session_store.update(session_id, session)

    return AnswerInterviewResponse(**result)

@router.get(
    "/interview/{sessionId}/report",
    response_model=ReportResponse,
    status_code=status.HTTP_200_OK,
    tags=["Interview"]
)
def get_report(sessionId: str):
    """
    Retrieves the summary report for a given session.

    Validations:
    - 404 Unknown session
    """
    session = session_store.get(sessionId)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Interview session '{sessionId}' not found."
        )

    # If in_progress, report is null
    report = None
    if session.status == Status.COMPLETE:
        report = session.report

    return ReportResponse(
        session_id=session.session_id,
        candidate_id=session.candidate_id,
        status=session.status,
        report=report
    )
