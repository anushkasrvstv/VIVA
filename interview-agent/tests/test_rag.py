import pytest

from app.data_loader import load_curriculum
from app.rag.curriculum_index import CurriculumIndex, reset_curriculum_index


@pytest.fixture(autouse=True)
def _no_embedding(monkeypatch):
    """Force the keyword index so tests are hermetic (no API calls)."""
    monkeypatch.setenv("MOCK_LLM", "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.fixture
def index():
    reset_curriculum_index()
    try:
        yield CurriculumIndex(load_curriculum())
    finally:
        reset_curriculum_index()


def test_chunks_one_document_per_day(index):
    assert len(index.chunks) == 31
    assert index.days[0] == 1
    assert index.days[-1] == 31
    assert index.mode == "keyword"


def test_chunk_text_contains_day_fields(index):
    text = index.retrieve(3)
    assert "Day 3: Chain-of-Thought & Structured Reasoning" in text
    assert "Objectives:" in text
    assert "Mission:" in text
    assert "Tools:" in text
    assert "OpenAI SDK" in text


def test_retrieve_prefers_exact_day(index):
    text = index.retrieve(3)
    assert text.startswith("Day 3:")


def test_retrieve_unknown_day_returns_empty(index):
    assert index.retrieve(999) == ""


def test_retrieve_query_returns_top_k_keyword(index):
    results = index.retrieve_query("json schema reasoning", k=3)
    assert len(results) == 3
    assert "Day 3" in results[0]


def test_retrieve_query_respects_k(index):
    assert len(index.retrieve_query("mission", k=1)) == 1
    assert len(index.retrieve_query("mission", k=99)) == 31


def test_retrieve_query_empty_index():
    index = CurriculumIndex([])
    assert index.retrieve(3) == ""
    assert index.retrieve_query("anything", k=3) == []
    assert index.mode == "keyword"


def test_get_curriculum_index_caches():
    from app.rag.curriculum_index import get_curriculum_index

    reset_curriculum_index()
    try:
        first = get_curriculum_index()
        second = get_curriculum_index()
        assert first is second
        assert len(first.days) == 31
    finally:
        reset_curriculum_index()
