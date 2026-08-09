from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel

# Enums
class Status(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"

class Difficulty(str, Enum):
    RECALL = "recall"
    APPLIED = "applied"
    SYSTEMS_THINKING = "systems-thinking"

class ReadinessSignal(str, Enum):
    NOT_YET = "not yet"
    CLOSE = "close"
    READY = "ready"
    STRONG = "strong"

class DepthReached(str, Enum):
    NOT_TOUCHED = "not_touched"
    RECALL = "recall"
    APPLIED = "applied"
    SYSTEMS_THINKING = "systems-thinking"


# Base model configuration for camelCase
class CamelCaseModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        use_enum_values=True
    )


# Nested Models
class Question(CamelCaseModel):
    question_id: str
    text: str
    topic: str
    day: int
    is_follow_up: bool
    difficulty: Difficulty

class Progress(CamelCaseModel):
    questions_asked: int
    distinct_days_covered: int
    min_questions_required: int
    min_days_required: int

class Strength(CamelCaseModel):
    topic: str
    day: int
    evidence: str

class GrowthArea(CamelCaseModel):
    topic: str
    day: int
    evidence: str
    suggested_next_step: str

class CoverageEntry(CamelCaseModel):
    day: int
    topics_covered: List[str]
    depth_reached: DepthReached

class Report(CamelCaseModel):
    overall_summary: str
    strengths: List[Strength]
    growth_areas: List[GrowthArea]
    coverage_map: List[CoverageEntry]
    communication_notes: str
    readiness_signal: ReadinessSignal


# Request/Response Models
class StartInterviewRequest(CamelCaseModel):
    candidate_id: Optional[str] = None

class StartInterviewResponse(CamelCaseModel):
    session_id: str
    candidate_id: str
    status: Status
    question: Question
    progress: Progress

class AnswerInterviewRequest(CamelCaseModel):
    session_id: Optional[str] = None
    question_id: Optional[str] = None
    answer: Optional[str] = Field(default=None, max_length=4000)

class AnswerInterviewResponse(CamelCaseModel):
    session_id: str
    status: Status
    question: Optional[Question] = None
    progress: Progress
    report: Optional[Report] = None

class ReportResponse(CamelCaseModel):
    session_id: str
    candidate_id: str
    status: Status
    report: Optional[Report] = None
