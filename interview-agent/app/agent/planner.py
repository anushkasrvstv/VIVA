from typing import Any, Dict, List

from app.data_loader import get_day


def _day_completed(candidate: Any, day: int) -> bool:
    """Returns True if the candidate's dailyProgress marks the day as completed."""
    if not isinstance(candidate, dict):
        return False
    for entry in candidate.get("dailyProgress") or []:
        if entry.get("day") == day:
            return entry.get("status") == "completed"
    return False


def select_interview_plan(candidate: Any) -> List[int]:
    """
    Builds the ordered list of days to probe for the interview.

    Algorithm:
    1. highestScoringDay
    2. lowestScoringDay
    3. all gapTopics (order preserved)
    4. day 13 if completed and not already included
    5. weakTopics until the plan length reaches 5 (or they are exhausted)
    6. deduplicated preserving insertion order
    7. padded to at least 4 days using curriculum days
    """
    summary = candidate.get("learningSignalSummary", {}) if isinstance(candidate, dict) else {}

    plan: List[int] = []

    highest = summary.get("highestScoringDay")
    if highest and highest not in plan:
        plan.append(highest)

    lowest = summary.get("lowestScoringDay")
    if lowest and lowest not in plan:
        plan.append(lowest)

    for day in summary.get("gapTopics") or []:
        if day not in plan:
            plan.append(day)

    if 13 not in plan and _day_completed(candidate, 13):
        plan.append(13)

    for day in summary.get("weakTopics") or []:
        if len(plan) >= 5:
            break
        if day not in plan:
            plan.append(day)

    if len(plan) < 4:
        for day in range(1, 32):
            if day not in plan:
                plan.append(day)
            if len(plan) >= 4:
                break

    return plan


def get_day_context(curriculum: Any, day: int) -> str:
    """
    Formats a day's context for an LLM prompt:
    title, learning objectives, mission, and tools.
    """
    day_obj = get_day(curriculum, day)
    if not day_obj:
        return f"Day {day}: unknown"

    title = day_obj.get("title", "Untitled")
    objectives = day_obj.get("learningObjectives") or []
    tools = day_obj.get("tools") or []
    mission = day_obj.get("mission", "")

    lines = [f"Day {day}: {title}", "Learning Objectives:"]
    lines.extend(f"- {objective}" for objective in objectives)
    lines.append("Tools:")
    lines.extend(f"- {tool}" for tool in tools)
    lines.append(f"Mission: {mission}")
    return "\n".join(lines)


def pick_next_day(session: Any) -> int:
    """
    Returns the first planned day not yet covered; if all planned days have
    been covered, returns the planned day with the fewest questions asked.
    """
    planned = session.planned_days or []
    if not planned:
        raise ValueError("Session has no planned days")

    for day in planned:
        if day not in session.days_covered:
            return day

    counts: Dict[int, int] = {}
    for turn in session.turn_history:
        day = (turn.get("question") or {}).get("day")
        if day is not None:
            counts[day] = counts.get(day, 0) + 1

    return min(planned, key=lambda day: counts.get(day, 0))


def should_follow_up(evaluation: Any, session: Any, current_day: int) -> bool:
    """
    Returns True when the last answer should be followed up on the same day.

    When the LLM evaluation explicitly reports a shouldFollowUp flag, that
    decision is honored. Otherwise it falls back to the heuristic: strong/neutral
    answers continue while fewer than 2 consecutive questions have been asked on
    that day. Once 2 consecutive questions are asked, the interview switches days.
    """
    if isinstance(evaluation, dict):
        explicit = evaluation.get("shouldFollowUp")
        if explicit is not None:
            return bool(explicit)

    consecutive = 0
    for turn in reversed(session.turn_history):
        if (turn.get("question") or {}).get("day") == current_day:
            consecutive += 1
        else:
            break
    return consecutive < 2


def escalate_difficulty(current: str, quality: str) -> str:
    """
    Returns the next difficulty level for a question based on the candidate's
    quality of the previous answer:
    - weak: stay at recall
    - neutral: move to applied
    - strong: move to applied, or systems-thinking if already applied
    """
    if quality == "weak":
        return "recall"
    if quality == "neutral":
        return "applied"
    if quality == "strong":
        if current == "applied":
            return "systems-thinking"
        if current == "systems-thinking":
            return "systems-thinking"
        return "applied"
    return current
