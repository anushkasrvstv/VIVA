from typing import Any, Dict, List, Optional

from app.agent.planner import get_day_context
from app.rag.curriculum_index import get_curriculum_index

SYSTEM_PROMPT = """You are a senior AI engineering interviewer for "The AI Cohort", a 31-day applied AI program for aspiring AI engineers.

Interview conduct rules:
- Ask exactly ONE question at a time. Never ask multi-part "laundry list" questions.
- Keep the tone conversational and direct, like a thoughtful senior engineer doing a 1:1.
- Reference the candidate's missions and daily progress when relevant to make questions personal and grounded.
- Match the requested difficulty (recall, applied, or systems-thinking).
- When asked for JSON, return ONLY valid JSON with no markdown fences or commentary."""


def _user(content: str) -> Dict[str, str]:
    return {"role": "user", "content": content}


def _find_day_progress(candidate: Dict[str, Any], day: int) -> Optional[Dict[str, Any]]:
    for entry in candidate.get("dailyProgress") or []:
        if entry.get("day") == day:
            return entry
    return None


def _skipped_topic_days(candidate: Dict[str, Any]) -> Dict[int, str]:
    skipped: Dict[int, str] = {}
    for entry in candidate.get("skippedTopics") or []:
        skipped[entry.get("day")] = entry.get("title")
    return skipped


def build_evaluate_prompt(question: str, answer: str, day_context: str) -> Dict[str, str]:
    """
    Builds the user message asking the model to evaluate a single answer.
    Expects a JSON-only response.
    """
    content = (
        "You are evaluating a candidate's answer in an AI engineering interview for The AI Cohort.\n\n"
        f"<day_context>\n{day_context}\n</day_context>\n\n"
        f"<question>\n{question}\n</question>\n\n"
        f"<answer>\n{answer}\n</answer>\n\n"
        "Return JSON ONLY with this exact shape:\n"
        '{"answerQuality": "weak"|"neutral"|"strong", "shouldFollowUp": boolean, '
        '"nextDifficulty": "recall"|"applied"|"systems-thinking", "briefReason": string, '
        '"evidenceQuote": string}\n\n'
        "Guidance:\n"
        "- answerQuality reflects correctness and depth relative to the day's learning objectives.\n"
        "- nextDifficulty is the difficulty the NEXT question should be, escalating on strong answers.\n"
        "- evidenceQuote: a short paraphrase of the strongest part of the answer, for the final report."
    )
    return _user(content)


def build_question_prompt(
    candidate: Dict[str, Any],
    day: int,
    day_context: str,
    difficulty: str,
    is_follow_up: bool,
    last_qa: Optional[Dict[str, str]] = None,
    progress: Optional[Any] = None,
    retrieved_context: Optional[str] = None,
) -> Dict[str, str]:
    """
    Builds the user message asking the model to generate the next interview question.
    Expects a JSON-only response.
    """
    name = candidate.get("name", "the candidate")
    skipped = _skipped_topic_days(candidate)
    day_progress = _find_day_progress(candidate, day)

    if retrieved_context is None:
        retrieved_context = get_curriculum_index().retrieve(day)

    parts = [
        f"You are interviewing {name} in The AI Cohort's 31-day program.",
        f"Generate the next question for this day:\n{day_context}",
    ]

    if retrieved_context:
        parts.append(f"Relevant curriculum reference:\n{retrieved_context}")

    if day in skipped:
        parts.append(
            f"Day {day} was skipped by this candidate. Frame the question compassionately, "
            f"e.g. \"Day {day} wasn't in your run — how would you approach...\""
        )

    if day_progress:
        parts.append(
            f"The candidate's past result for day {day}: "
            f"missionScore={day_progress.get('missionScore')}, signal={day_progress.get('signal')}, "
            f"attempts={day_progress.get('attempts')}, notes=\"{day_progress.get('notes')}\". "
            "Reference concrete details from these notes (e.g. target scores or test inputs) when relevant."
        )

    if is_follow_up and last_qa:
        parts.append(
            "This is a FOLLOW-UP question. It MUST reference a specific detail from the candidate's last answer:\n"
            f"<last_question>\n{last_qa.get('question')}\n</last_question>\n"
            f"<last_answer>\n{last_qa.get('answer')}\n</last_answer>"
        )
    elif is_follow_up:
        parts.append("This is a FOLLOW-UP question that digs one level deeper into the previous answer.")

    parts.append(f"Target difficulty: {difficulty}.")

    if progress is not None:
        if hasattr(progress, "model_dump"):
            progress = progress.model_dump(by_alias=True)
        parts.append(
            f"Session progress so far: {progress.get('questionsAsked')} questions asked across "
            f"{progress.get('distinctDaysCovered')} distinct days "
            f"(minimum {progress.get('minQuestionsRequired')} questions and {progress.get('minDaysRequired')} days)."
        )

    parts.append(
        "Ask exactly ONE question. Return JSON ONLY with this exact shape:\n"
        '{"text": string, "topic": string, "day": int, "isFollowUp": boolean, '
        '"difficulty": "recall"|"applied"|"systems-thinking"}\n'
        "- \"topic\" MUST be the exact curriculum title shown in the \"Day N:\" line above."
    )

    return _user("\n\n".join(parts))


def build_report_prompt(
    turn_history: List[Dict[str, Any]],
    candidate: Dict[str, Any],
    curriculum: Any,
) -> Dict[str, str]:
    """
    Builds the user message asking the model to generate the final interview
    report. Expects a JSON-only response matching the API Report schema
    (camelCase keys).
    """
    covered_days: List[int] = []
    transcript: List[str] = []
    for turn in turn_history:
        question = turn.get("question") or {}
        answer = turn.get("answer") or ""
        evaluation = turn.get("evaluation") or {}
        day = question.get("day")
        if day is not None and day not in covered_days:
            covered_days.append(day)
        transcript.append(
            f"Q ({question.get('questionId')} | day {day} | {question.get('difficulty')}): "
            f"{question.get('text')}\n"
            f"A: {answer}\n"
            f"Evaluation: quality={evaluation.get('answerQuality')} | "
            f"evidenceQuote=\"{turn.get('evidence') or evaluation.get('evidenceQuote')}\""
        )

    day_contexts = "\n\n".join(get_day_context(curriculum, d) for d in sorted(covered_days))

    summary = candidate.get("learningSignalSummary") or {}
    profile = (
        f"Name: {candidate.get('name', 'N/A')}\n"
        f"Cohort start: {candidate.get('cohortStartDate', 'N/A')} | Current day: {candidate.get('currentDay')} | "
        f"Overall completion rate: {candidate.get('overallCompletionRate')}\n"
        f"Strong topics: {summary.get('strongTopics')}\n"
        f"Weak topics: {summary.get('weakTopics')}\n"
        f"Gap topics (skipped): {summary.get('gapTopics')}\n"
        f"Skipped topics: {[t for t in candidate.get('skippedTopics') or []]}"
    )

    content = (
        "You are generating the final interview report for The AI Cohort. Use the transcript below "
        "and the candidate profile to produce a grounded report.\n\n"
        f"<candidate_profile>\n{profile}\n</candidate_profile>\n\n"
        f"<covered_days>\n{day_contexts}\n</covered_days>\n\n"
        f"<transcript>\n{chr(10).join(transcript)}\n</transcript>\n\n"
        "Return JSON ONLY with this exact shape (camelCase keys, matching the API schema):\n"
        '{\n'
        '  "overallSummary": string,\n'
        '  "strengths": [{"topic": string, "day": int, "evidence": string}],\n'
        '  "growthAreas": [{"topic": string, "day": int, "evidence": string, "suggestedNextStep": string}],\n'
        '  "coverageMap": [{"day": int, "topicsCovered": [string], "depthReached": '
        '"not_touched"|"recall"|"applied"|"systems-thinking"}],\n'
        '  "communicationNotes": string,\n'
        '  "readinessSignal": "not yet"|"close"|"ready"|"strong"\n'
        '}\n\n'
        "Guidance:\n"
        "- \"topic\" in strengths/growthAreas and coverageMap must match the exact curriculum titles.\n"
        "- Cite concrete evidence from the candidate's answers (paraphrase, don't invent).\n"
        "- depthReached reflects the deepest level demonstrated per day (recall < applied < systems-thinking).\n\n"
        "Hard requirements:\n"
        "- overallSummary: exactly 2-3 sentences.\n"
        "- strengths: 2-4 items, each from a day where the stored evaluation quality was \"strong\"; "
        "evidence must paraphrase the turn's evidenceQuote.\n"
        "- growthAreas: 2-4 items. MUST include every skipped day listed in the candidate profile "
        "(e.g. days 9 and 19) and the weakest covered day (e.g. day 27 if covered). "
        "suggestedNextStep MUST start with \"Revisit Day N mission:\" followed by a concrete action "
        "from that day's curriculum mission.\n"
        "- coverageMap: exactly one entry per distinct day in the transcript; "
        "topicsCovered is the exact curriculum title; depthReached is the deepest difficulty reached "
        "(not_touched < recall < applied < systems-thinking).\n"
        "- communicationNotes: 1-2 sentences on clarity and hedging.\n"
        "- readinessSignal rubric: strong = >=3 systems-thinking answers with no major gaps; "
        "ready = solid applied answers, minor gaps; close = strong on prompting/RAG but weak on "
        "deployment or skipped topics; not yet = mostly weak or unable to answer."
    )
    return _user(content)
