from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


Stage = Literal["project", "technical", "report"]
StageStep = Literal[
    "background",
    "contribution",
    "implementation",
    "failure_tradeoff",
    "review",
]
RunStatus = Literal["running", "waiting_user", "completed", "failed"]
GapType = Literal["project_evidence", "technical_principle", "merged"]
Severity = Literal["low", "medium", "high", "critical"]


class ExperienceItem(BaseModel):
    experience_id: str = Field(default_factory=lambda: str(uuid4()))
    title: str
    summary: str = ""
    technologies: list[str] = Field(default_factory=list)
    source_ref: str | None = None


class GapItem(BaseModel):
    gap_type: GapType
    evidence: str
    missing_points: list[str] = Field(default_factory=list)
    severity: Severity
    is_core_gap: bool
    confidence: float = Field(ge=0.0, le=1.0)
    source_refs: list[str] = Field(default_factory=list)
    hint: str | None = None


class AnswerEvaluation(BaseModel):
    answer_id: str = Field(default_factory=lambda: str(uuid4()))
    gap_items: list[GapItem] = Field(default_factory=list)
    covered_points: list[str] = Field(default_factory=list)
    score: float | None = Field(default=None, ge=0.0, le=100.0)


class InterviewEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    node_name: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class InterviewState(BaseModel):
    session_id: str
    run_id: str
    resume_id: str
    stage: Stage = "project"
    stage_step: StageStep = "background"
    experience_items: list[ExperienceItem] = Field(default_factory=list)
    active_experience_id: str | None = None
    candidate_answer: str | None = None
    current_question: str | None = None
    asked_questions: list[str] = Field(default_factory=list)
    evaluation: AnswerEvaluation | None = None
    evidence_gaps: list[GapItem] = Field(default_factory=list)
    theory_gaps: list[GapItem] = Field(default_factory=list)
    report_items: list[dict] = Field(default_factory=list)
    followup_count: int = Field(default=0, ge=0)
    events: list[InterviewEvent] = Field(default_factory=list)
    status: RunStatus = "running"
    error: dict | None = None

    @classmethod
    def new(cls, session_id: str, resume_id: str) -> "InterviewState":
        return cls(
            session_id=session_id,
            run_id=str(uuid4()),
            resume_id=resume_id,
        )
