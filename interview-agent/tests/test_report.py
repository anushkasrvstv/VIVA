import re

import pytest

from app.agent import mock_responses, orchestrator, report
from app.data_loader import get_candidate, load_curriculum
from app.session_store import SessionState


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    """Run report tests against the canned MOCK_LLM responses."""
    monkeypatch.setenv("MOCK_LLM", "1")


async def _completed_session():
    candidate = get_candidate("cand_0042")
    curriculum = load_curriculum()
    fields, _ = await orchestrator.start_interview(candidate, curriculum)
    session = SessionState(
        session_id="sess_report",
        candidate_id="cand_0042",
        status="in_progress",
        **fields,
    )
    for i in range(8):
        result = await orchestrator.process_answer(
            session, f"Demo answer {i + 1}", candidate, curriculum,
        )
        if result["status"] == "complete":
            break
    assert result["status"] == "complete"
    return session, candidate, curriculum


@pytest.mark.asyncio
async def test_build_report_is_compliant():
    """Deterministic report satisfies all field-level rules."""
    session, candidate, curriculum = await _completed_session()
    report_obj = report.build_report(session.turn_history, candidate, curriculum)

    # overallSummary: 2-3 sentences
    sentences = [s for s in re.split(r"(?<=[.!?]) ", report_obj.overall_summary) if s.strip()]
    assert 2 <= len(sentences) <= 3

    # strengths: 2-4 items, curriculum titles, evidence from evidenceQuote
    assert 2 <= len(report_obj.strengths) <= 4
    for strength in report_obj.strengths:
        assert strength.topic
        assert strength.evidence
    assert any(s.day == 3 for s in report_obj.strengths)

    # growthAreas: 2-4 items, must include skipped 9/19 and covered weak day 27
    growth_days = [g.day for g in report_obj.growth_areas]
    assert 2 <= len(report_obj.growth_areas) <= 4
    assert 9 in growth_days
    assert 19 in growth_days
    assert 27 in growth_days
    for growth in report_obj.growth_areas:
        assert growth.suggested_next_step.startswith(f"Revisit Day {growth.day} mission:")
        assert growth.evidence

    # coverageMap: one entry per distinct day, depth = deepest reached
    covered = sorted({t["question"]["day"] for t in session.turn_history})
    assert [c.day for c in report_obj.coverage_map] == covered
    for entry in report_obj.coverage_map:
        assert entry.depth_reached in {"not_touched", "recall", "applied", "systems-thinking"}
        assert entry.topics_covered == [
            next(
                t for t in load_curriculum()["curriculum"]
                if t.get("day") == entry.day
            )["title"]
        ]
    day13 = next(c for c in report_obj.coverage_map if c.day == 13)
    assert day13.depth_reached == "systems-thinking"

    # communicationNotes: 1-2 sentences
    note_sentences = [s for s in re.split(r"(?<=[.!?]) ", report_obj.communication_notes) if s.strip()]
    assert 1 <= len(note_sentences) <= 2

    # readinessSignal: valid enum
    assert report_obj.readiness_signal in {"not yet", "close", "ready", "strong"}


@pytest.mark.asyncio
async def test_generate_report_mock_uses_fixture():
    """Mock mode returns the canned Priya report fixture."""
    session, candidate, curriculum = await _completed_session()
    report_obj = await report.generate_report(session.turn_history, candidate, curriculum)
    assert report_obj.readiness_signal == "close"
    assert report_obj.overall_summary.startswith("Priya")
    assert report_obj == report.Report(**mock_responses.REPORT)


@pytest.mark.asyncio
async def test_generate_report_falls_back_when_llm_raises(monkeypatch):
    """Real mode falls back to the deterministic builder when the LLM call fails."""
    session, candidate, curriculum = await _completed_session()
    monkeypatch.delenv("MOCK_LLM", raising=False)

    def _boom(*args, **kwargs):
        raise RuntimeError("LLM unavailable")

    monkeypatch.setattr(report, "call_openai_json", _boom)
    report_obj = await report.generate_report(session.turn_history, candidate, curriculum)

    assert report_obj.readiness_signal in {"not yet", "close", "ready", "strong"}
    assert report_obj.strengths


@pytest.mark.asyncio
async def test_generate_report_falls_back_on_invalid_llm_output(monkeypatch):
    """Real mode falls back when the LLM returns something that fails validation."""
    session, candidate, curriculum = await _completed_session()
    monkeypatch.delenv("MOCK_LLM", raising=False)

    monkeypatch.setattr(report, "call_openai_json", lambda messages: {"bogus": "payload"})
    report_obj = await report.generate_report(session.turn_history, candidate, curriculum)

    assert report_obj.readiness_signal in {"not yet", "close", "ready", "strong"}
    assert report_obj.strengths


@pytest.mark.asyncio
async def test_generate_report_uses_llm_when_real(monkeypatch):
    """Real mode uses the LLM output when it validates."""
    session, candidate, curriculum = await _completed_session()
    monkeypatch.delenv("MOCK_LLM", raising=False)

    monkeypatch.setattr(report, "call_openai_json", lambda messages: mock_responses.REPORT)
    report_obj = await report.generate_report(session.turn_history, candidate, curriculum)

    assert report_obj.readiness_signal == "close"
    assert report_obj == report.Report(**mock_responses.REPORT)
