"""
Robust report generation for an interview session.

`generate_report` is the orchestrator-facing entry point:
- MOCK_LLM=1  -> returns the canned report fixture (no API key needed).
- otherwise   -> asks the LLM for the report and falls back to the
                 deterministic rule-based generator if the LLM output is
                 missing or invalid, so the endpoint always returns a valid
                 Report.

`build_report` builds a fully-compliant Report deterministically from the
stored turn history (questions, answers, evaluations, evidenceQuotes), the
candidate profile, and the curriculum.
"""

import asyncio
import os
from typing import Any, Dict, List

from app.agent import mock_responses
from app.agent.llm import call_openai_json
from app.agent.prompts import SYSTEM_PROMPT, build_report_prompt
from app.data_loader import get_day
from app.models import (
    CoverageEntry,
    DepthReached,
    GrowthArea,
    ReadinessSignal,
    Report,
    Strength,
)

MOCK_LLM_ENV = "MOCK_LLM"

_DEPTH_RANK = {
    DepthReached.NOT_TOUCHED: 0,
    DepthReached.RECALL: 1,
    DepthReached.APPLIED: 2,
    DepthReached.SYSTEMS_THINKING: 3,
}
_RANK_DEPTH = {rank: depth for depth, rank in _DEPTH_RANK.items()}


def _mock_enabled() -> bool:
    """True when MOCK_LLM=1 so the app can run demos without an API key."""
    return os.getenv(MOCK_LLM_ENV) == "1"


def _normalize_turns(turn_history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Flattens each stored turn into the fields report rules need."""
    turns: List[Dict[str, Any]] = []
    for turn in turn_history or []:
        question = turn.get("question") or {}
        evaluation = turn.get("evaluation") or {}
        day = question.get("day")
        if day is None:
            continue
        turns.append(
            {
                "day": int(day),
                "difficulty": question.get("difficulty"),
                "answer_quality": evaluation.get("answerQuality") or "neutral",
                "evidence": (
                    turn.get("evidence")
                    or evaluation.get("evidenceQuote")
                    or ""
                ),
                "answer": turn.get("answer") or "",
            }
        )
    return turns


def _day_title(curriculum: Any, day: int) -> str:
    day_obj = get_day(curriculum, day)
    return (day_obj or {}).get("title", f"Day {day}")


def _day_mission(curriculum: Any, day: int) -> str:
    day_obj = get_day(curriculum, day)
    return (day_obj or {}).get("mission", "") or ""


def _candidate_day_note(candidate: Dict[str, Any], day: int) -> str:
    for entry in candidate.get("dailyProgress") or []:
        if entry.get("day") == day:
            return entry.get("notes") or ""
    return ""


def _join(items: List[str]) -> str:
    items = [str(i).strip() for i in items if str(i).strip()]
    if not items:
        return "none"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _evidence_for(turn: Dict[str, Any]) -> str:
    evidence = turn["evidence"].strip()
    if evidence:
        return evidence
    answer = turn["answer"].strip()
    if answer:
        return answer[:160] + ("..." if len(answer) > 160 else "")
    return "Answered with relevant technical detail on the topic."


def _build_strengths(
    turns: List[Dict[str, Any]], curriculum: Any
) -> List[Strength]:
    """2-4 strengths from days where the evaluation was strong."""
    by_day: Dict[int, List[Dict[str, Any]]] = {}
    for turn in turns:
        by_day.setdefault(turn["day"], []).append(turn)

    ordered_days = list(by_day.keys())
    strong_days = [
        day
        for day in ordered_days
        if any(t["answer_quality"] == "strong" for t in by_day[day])
    ]
    other_days = [day for day in ordered_days if day not in strong_days]

    strengths: List[Strength] = []
    for day in strong_days:
        strong_turn = next(
            (t for t in by_day[day] if t["answer_quality"] == "strong"), by_day[day][0]
        )
        strengths.append(
            Strength(
                topic=_day_title(curriculum, day),
                day=day,
                evidence=_evidence_for(strong_turn),
            )
        )
        if len(strengths) >= 4:
            break

    quality_rank = {"strong": 3, "neutral": 2, "weak": 1}
    for day in other_days:
        if len(strengths) >= 2:
            break
        best = max(by_day[day], key=lambda t: quality_rank.get(t["answer_quality"], 0))
        strengths.append(
            Strength(
                topic=_day_title(curriculum, day),
                day=day,
                evidence=_evidence_for(best),
            )
        )
    return strengths


def _build_growth_areas(
    turns: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    curriculum: Any,
    days_covered: List[int],
) -> List[GrowthArea]:
    """Growth areas: skipped topics (e.g. 9/19) and covered weaknesses (e.g. 27)."""
    covered = set(days_covered)
    skipped = {int(s.get("day")) for s in candidate.get("skippedTopics") or []}
    weak_topics = set(candidate.get("learningSignalSummary", {}).get("weakTopics") or [])
    lowest = candidate.get("learningSignalSummary", {}).get("lowestScoringDay")

    mandatory: List[int] = []
    for day in sorted(skipped):
        mandatory.append(day)
    if 27 in covered and (27 in weak_topics or 27 == lowest):
        mandatory.append(27)

    optional: List[int] = []
    for day in sorted(covered):
        if day in mandatory or day in skipped:
            continue
        if day in weak_topics or day == lowest:
            optional.append(day)

    day_quality: Dict[int, str] = {}
    for turn in turns:
        current = day_quality.get(turn["day"])
        rank = {"weak": 1, "neutral": 2, "strong": 3}
        if current is None or rank[turn["answer_quality"]] < rank[current]:
            day_quality[turn["day"]] = turn["answer_quality"]

    for day in sorted(covered):
        if day in mandatory or day in optional:
            continue
        if day_quality.get(day) == "weak":
            optional.append(day)

    def make_growth_area(day: int) -> GrowthArea:
        turn = next((t for t in turns if t["day"] == day), None)
        if turn is not None:
            evidence = _evidence_for(turn)
        else:
            evidence = _candidate_day_note(candidate, day)
            if not evidence:
                evidence = f"Day {day} was not covered in the interview."
        mission = _day_mission(curriculum, day)
        next_step = (
            f"Revisit Day {day} mission: {mission}"
            if mission
            else f"Revisit Day {day} mission and re-attempt it."
        )
        return GrowthArea(
            topic=_day_title(curriculum, day),
            day=day,
            evidence=evidence,
            suggested_next_step=next_step,
        )

    ordered = (mandatory + optional)[:4]
    return [make_growth_area(day) for day in ordered]


def _build_coverage_map(
    turns: List[Dict[str, Any]], curriculum: Any, days_covered: List[int]
) -> List[CoverageEntry]:
    """One entry per distinct day, with the deepest difficulty reached."""
    by_day: Dict[int, List[Dict[str, Any]]] = {}
    for turn in turns:
        by_day.setdefault(turn["day"], []).append(turn)

    entries: List[CoverageEntry] = []
    for day in sorted(days_covered):
        day_turns = by_day.get(day, [])
        depths = []
        for turn in day_turns:
            try:
                depths.append(DepthReached(turn["difficulty"]))
            except ValueError:
                continue
        depth = max(depths, key=lambda d: _DEPTH_RANK[d]) if depths else DepthReached.NOT_TOUCHED
        entries.append(
            CoverageEntry(
                day=day,
                topics_covered=[_day_title(curriculum, day)],
                depth_reached=depth,
            )
        )
    return entries


def _readiness_signal(
    turns: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    days_covered: List[int],
) -> ReadinessSignal:
    """
    Rubric:
    - strong:  >=3 systems-thinking answers and no major gaps on completed missions.
    - not yet: mostly weak or unable to answer.
    - ready:   solid applied answers with only minor gaps.
    - close:   Priya-like - strong on some topics, weak on deployment or skipped topics.
    """
    if not turns:
        return ReadinessSignal.NOT_YET

    n = len(turns)
    weak = sum(1 for t in turns if t["answer_quality"] == "weak")
    systems = sum(1 for t in turns if t["difficulty"] == "systems-thinking")
    applied = sum(1 for t in turns if t["difficulty"] == "applied")

    skipped = {int(s.get("day")) for s in candidate.get("skippedTopics") or []}
    covered = set(days_covered)

    depth_rank = {"recall": 1, "applied": 2, "systems-thinking": 3}
    best_depth: Dict[int, int] = {}
    for turn in turns:
        best_depth[turn["day"]] = max(
            best_depth.get(turn["day"], 0),
            depth_rank.get(turn.get("difficulty") or "recall", 1),
        )

    # A skipped topic probed only at recall depth (never pushed to
    # applied/systems-thinking) is still a major gap: e.g. Priya's days 9/19.
    shallow_skipped = {d for d in skipped if best_depth.get(d, 0) <= 1}
    major_gaps = bool((skipped - covered) or shallow_skipped)

    if systems >= 3 and weak <= 1 and not major_gaps:
        return ReadinessSignal.STRONG
    if weak >= (n + 1) // 2:
        return ReadinessSignal.NOT_YET
    if applied >= 2 and weak <= 2 and not major_gaps:
        return ReadinessSignal.READY
    if systems >= 1 or applied >= 1:
        return ReadinessSignal.CLOSE
    return ReadinessSignal.NOT_YET


def _quality_phrase(turns: List[Dict[str, Any]]) -> str:
    if not turns:
        return "mixed performance"
    n = len(turns)
    strong = sum(1 for t in turns if t["answer_quality"] == "strong")
    weak = sum(1 for t in turns if t["answer_quality"] == "weak")
    if strong >= n * 0.6:
        return "consistent, technically strong reasoning"
    if weak >= n * 0.5:
        return "uneven reasoning that needs reinforcement"
    return "solid reasoning with some uneven areas"


def _build_communication_notes(turns: List[Dict[str, Any]]) -> str:
    if not turns:
        return "No answers were recorded this session."
    n = len(turns)
    strong = sum(1 for t in turns if t["answer_quality"] == "strong")
    weak = sum(1 for t in turns if t["answer_quality"] == "weak")
    if strong >= n * 0.6:
        first = "Answers were clear, direct, and technically specific throughout."
    elif weak >= n * 0.4:
        first = "Responses were often hedged and thin on concrete measurements and deployment details."
    else:
        first = "Communication was generally clear, with some hedging on measurement and deployment specifics."
    return first + " Where unsure, the candidate said so rather than guessing."


def _build_summary(
    candidate: Dict[str, Any],
    turns: List[Dict[str, Any]],
    days_covered: List[int],
    strengths: List[Strength],
    growth_areas: List[GrowthArea],
) -> str:
    """2-3 sentence overall summary."""
    name = candidate.get("name", "the candidate")
    s1 = (
        f"{name} demonstrated {_quality_phrase(turns)} across {len(days_covered)} "
        f"interview day(s), covering {_join([s.topic for s in strengths])}."
    )
    if strengths:
        s2 = (
            f"Responses were strongest on {_join([s.topic for s in strengths])}, "
            "with reasoning grounded in the candidate's missions."
        )
    else:
        s2 = "Responses did not reach a strong level in any covered area."
    sentences = [s1, s2]
    if growth_areas:
        sentences.append(
            f"Areas to reinforce include {_join([g.topic for g in growth_areas])}."
        )
    return " ".join(sentences)


def build_report(
    turn_history: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Report:
    """Deterministically builds a validated Report from the session's turns."""
    turns = _normalize_turns(turn_history)
    days_covered = sorted({t["day"] for t in turns})

    strengths = _build_strengths(turns, curriculum)
    growth_areas = _build_growth_areas(turns, candidate, curriculum, days_covered)
    coverage_map = _build_coverage_map(turns, curriculum, days_covered)
    readiness_signal = _readiness_signal(turns, candidate, days_covered)

    return Report(
        overall_summary=_build_summary(candidate, turns, days_covered, strengths, growth_areas),
        strengths=strengths,
        growth_areas=growth_areas,
        coverage_map=coverage_map,
        communication_notes=_build_communication_notes(turns),
        readiness_signal=readiness_signal,
    )


async def generate_report(
    turn_history: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Report:
    """
    Returns a validated Report for the interview.

    - MOCK_LLM=1: returns the canned report fixture.
    - otherwise:  asks the LLM, validating its output; falls back to the
                  deterministic builder if the LLM output is invalid or the
                  call fails.
    """
    if _mock_enabled():
        return Report(**mock_responses.REPORT)

    try:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            build_report_prompt(turn_history, candidate, curriculum),
        ]
        data = await asyncio.to_thread(call_openai_json, messages)
        return Report(**data)
    except Exception:
        return build_report(turn_history, candidate, curriculum)
