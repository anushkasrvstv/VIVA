"""Lightweight in-memory RAG index over the 31-day curriculum.

Chunks each curriculum day into a single document and either embeds the chunks
with OpenAI ``text-embedding-3-small`` or falls back to a keyword (token
overlap) index when no API key is present, when MOCK_LLM mode is active, or
when the embedding call fails for any reason.
"""

import math
import os
import re
from typing import Any, Dict, List, Optional

from app.data_loader import load_curriculum

EMBEDDING_MODEL = "text-embedding-3-small"

_WORD_RE = re.compile(r"[a-z0-9]+")


def _chunk_text(day_obj: Dict[str, Any]) -> str:
    """Builds the single text chunk for one curriculum day."""
    day = day_obj.get("day")
    title = day_obj.get("title", "Untitled")
    objectives = "; ".join(day_obj.get("learningObjectives") or [])
    mission = day_obj.get("mission", "")
    tools = ", ".join(day_obj.get("tools") or [])

    parts = [f"Day {day}: {title}."]
    if objectives:
        parts.append(f"Objectives: {objectives}.")
    if mission:
        parts.append(f"Mission: {mission}.")
    if tools:
        parts.append(f"Tools: {tools}.")
    return " ".join(parts)


def _is_mock_mode() -> bool:
    return os.getenv("MOCK_LLM") == "1"


def _tokens(text: str) -> List[str]:
    return _WORD_RE.findall(text.lower())


def _keyword_score(query_tokens: List[str], text: str) -> float:
    """Scores a chunk by how many distinct query tokens appear in it."""
    corpus = _tokens(text)
    if not corpus:
        return 0.0
    return sum(1 for token in query_tokens if token in corpus)


def _cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class _Chunk:
    __slots__ = ("day", "text", "vector")

    def __init__(self, day: int, text: str, vector: Optional[List[float]] = None) -> None:
        self.day = day
        self.text = text
        self.vector = vector


class CurriculumIndex:
    """In-memory curriculum index with vector retrieval + keyword fallback."""

    def __init__(self, curriculum: Any) -> None:
        days = curriculum.get("curriculum") if isinstance(curriculum, dict) else curriculum
        days = days if isinstance(days, list) else []

        self._chunks: List[_Chunk] = []
        self._by_day: Dict[int, str] = {}
        self._use_vectors = False
        self._client: Any = None

        for day_obj in days:
            day = day_obj.get("day")
            if day is None:
                continue
            day = int(day)
            self._chunks.append(_Chunk(day, _chunk_text(day_obj)))
            self._by_day[day] = self._chunks[-1].text

        self._min_day = min((c.day for c in self._chunks), default=0)
        self._max_day = max((c.day for c in self._chunks), default=0)

        self._build_embeddings()

    def _build_embeddings(self) -> None:
        """Embeds all chunks in one call; on any failure keeps keyword mode."""
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or _is_mock_mode() or not self._chunks:
            return
        try:
            from openai import OpenAI

            self._client = OpenAI(
                api_key=api_key,
                base_url=os.getenv("OPENAI_BASE_URL") or None,
            )
            response = self._client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=[chunk.text for chunk in self._chunks],
            )
            for chunk, data in zip(self._chunks, response.data):
                chunk.vector = list(data.embedding)
            self._use_vectors = True
        except Exception:  # noqa: BLE001 - graceful fallback to keyword index
            self._client = None
            self._use_vectors = False

    @property
    def mode(self) -> str:
        """Which retrieval backend is active: 'vector' or 'keyword'."""
        return "vector" if self._use_vectors else "keyword"

    @property
    def chunks(self) -> List[str]:
        return [chunk.text for chunk in self._chunks]

    @property
    def days(self) -> List[int]:
        return [chunk.day for chunk in self._chunks]

    def retrieve(self, day: int) -> str:
        """Returns the context chunk for a day (prefers an exact day match)."""
        day = int(day)
        exact = self._by_day.get(day)
        if exact is not None:
            return exact
        if self._chunks and self._min_day <= day <= self._max_day:
            return self.retrieve_query(f"Day {day}", k=1)[0]
        return ""

    def retrieve_query(self, query: str, k: int = 3) -> List[str]:
        """Returns the top-k most relevant chunk texts for the query."""
        if k <= 0 or not self._chunks:
            return []
        ranked = self._rank_by_vector(query)
        if ranked is None:
            ranked = self._rank_by_keyword(query)
        return [chunk.text for chunk in ranked[:k]]

    def _rank_by_vector(self, query: str) -> Optional[List[_Chunk]]:
        if not self._use_vectors or not self._client:
            return None
        try:
            response = self._client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=[query],
            )
            query_vector = list(response.data[0].embedding)
        except Exception:  # noqa: BLE001 - fall back to keyword ranking
            return None
        return sorted(
            self._chunks,
            key=lambda c: _cosine(query_vector, c.vector or []),
            reverse=True,
        )

    def _rank_by_keyword(self, query: str) -> List[_Chunk]:
        query_tokens = _tokens(query)
        return sorted(
            self._chunks,
            key=lambda c: _keyword_score(query_tokens, c.text),
            reverse=True,
        )


_index: Optional[CurriculumIndex] = None


def get_curriculum_index(curriculum: Any = None) -> CurriculumIndex:
    """Returns the process-wide curriculum index, building it on first use."""
    global _index
    if _index is None:
        _index = CurriculumIndex(
            curriculum if curriculum is not None else load_curriculum()
        )
    return _index


def reset_curriculum_index() -> None:
    """Clears the cached index (used by tests)."""
    global _index
    _index = None
