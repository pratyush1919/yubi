from datetime import datetime, timezone
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Severity(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker: str = Field(min_length=1, max_length=40)
    text: str = Field(max_length=100_000)

    @field_validator("speaker")
    @classmethod
    def valid_speaker(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"agent", "customer", "system"}:
            raise ValueError("speaker must be agent, customer, or system")
        return value


class CallInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: str = Field(min_length=1, max_length=200)
    transcript: list[Turn] = Field(min_length=1, max_length=2_000)
    metadata: dict[str, object] = Field(default_factory=dict)

    @field_validator("call_id")
    @classmethod
    def nonblank_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("call_id cannot be blank")
        return value

    @field_validator("transcript")
    @classmethod
    def bounded_transcript(cls, turns: list[Turn]) -> list[Turn]:
        if sum(len(turn.text) for turn in turns) > 500_000:
            raise ValueError("transcript exceeds 500,000 characters")
        if not any(turn.text.strip() for turn in turns):
            raise ValueError("transcript cannot be empty")
        return turns


class Evidence(BaseModel):
    turn_index: int = Field(ge=0)
    speaker: str
    quote: str = Field(min_length=1, max_length=500)


class Finding(BaseModel):
    rule_id: str
    category: str
    severity: Severity
    description: str
    evidence: Evidence
    source: str = "deterministic"


class AuditResult(BaseModel):
    call_id: str
    status: str
    risk_score: int = Field(ge=0, le=100)
    findings: list[Finding]
    review_required: bool
    semantic_status: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duplicate: bool = False


class ReviewUpdate(BaseModel):
    reviewer: str = Field(min_length=1, max_length=200)
    decision: str = Field(pattern="^(approved|rejected|escalated)$")
    note: str = Field(default="", max_length=2000)
