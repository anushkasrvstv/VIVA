"""Dev-only debug endpoints. NOT part of the submission surface."""

from fastapi import APIRouter, HTTPException

from app.rag.curriculum_index import get_curriculum_index

router = APIRouter()


@router.get("/debug/day/{day}", tags=["Debug (dev only)"])
def debug_day(day: int):
    """
    Returns the indexed curriculum chunk for a day (dev only).

    Useful for inspecting what the RAG layer stores and which retrieval
    backend (vector vs keyword) is active.
    """
    index = get_curriculum_index()
    context = index.retrieve(day)
    if not context:
        raise HTTPException(
            status_code=404,
            detail=f"Day {day} not found in the curriculum index.",
        )
    return {"day": day, "context": context, "mode": index.mode}
