"""Pydantic request/response models.

Request models enforce input limits. Response models document the shape of the
API in the automatically generated OpenAPI docs at /docs.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend import config


class AnalyzeRequest(BaseModel):
    symptoms: list[str] = Field(default_factory=list, description="Selected symptom names or ids")
    risk_factors: list[str] = Field(
        default_factory=list, description="Optional risk factors selected by the user"
    )

    @field_validator("symptoms", "risk_factors")
    @classmethod
    def clean_values(cls, values: list[str]) -> list[str]:
        # Enforce the limit on the submitted list before de-duplicating, so an
        # oversized request is rejected rather than silently reduced.
        if len(values) > config.MAX_SYMPTOMS_PER_REQUEST:
            raise ValueError(
                f"Please select no more than {config.MAX_SYMPTOMS_PER_REQUEST} items."
            )
        cleaned: list[str] = []
        for value in values:
            if not isinstance(value, str):
                raise ValueError("Symptoms and risk factors must be text values.")
            text = value.strip()
            if not text:
                continue
            if len(text) > 80:
                raise ValueError("Each symptom or risk-factor name must be 80 characters or fewer.")
            if text not in cleaned:
                cleaned.append(text)
        return cleaned


class TripleQueryRequest(BaseModel):
    subject: str | None = Field(default=None, max_length=80)
    predicate: str | None = Field(default=None, max_length=80)
    object: str | None = Field(default=None, max_length=80)


class NLQRequest(BaseModel):
    question: str = Field(min_length=1, max_length=config.MAX_TEXT_LENGTH)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Please enter a question.")
        return text


class SparqlRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


# -- response models ---------------------------------------------------------
class SymptomRef(BaseModel):
    id: str
    name: str


class TripleOut(BaseModel):
    subject: str
    subject_id: str
    predicate: str
    object: str
    object_id: str
    object_type: str


class SourceOut(BaseModel):
    id: str
    name: str
    publisher: str
    url: str
    accessed: str
    supports: str


class RuleOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    conditions: list[SymptomRef]
    min_conditions: int
    target: str
    target_name: str
    strength: str
    bonus: float
    rationale: str
    caution: str = ""
    requires_all: bool
    statement: str


class ScoreRow(BaseModel):
    label: str
    weight: int
    value_percent: int
    detail: str


class MatchResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    rank: int = 0
    condition: str
    condition_id: str
    match_level: str
    match_level_key: str
    match_score: float
    match_percent: int
    matched_symptoms: list[SymptomRef]
    unreported_symptoms: list[SymptomRef]
    matched_count: int
    known_symptom_count: int
    reported_count: int
    risk_factors: list[dict[str, Any]] = Field(default_factory=list)
    matched_risk_factors: list[SymptomRef] = Field(default_factory=list)
    consultations: list[dict[str, Any]] = Field(default_factory=list)
    rule: dict[str, Any] | None = None
    supporting_facts: list[TripleOut] = Field(default_factory=list)
    sources: list[SourceOut] = Field(default_factory=list)
    definition: str = ""
    note: str = ""
    when_to_seek_care: str = ""
    explanation: str = ""
    why: str = ""
    score_breakdown: list[ScoreRow] = Field(default_factory=list)
    score_components: dict[str, float] = Field(default_factory=dict)


class AnalyzeResponse(BaseModel):
    results: list[MatchResult]
    weak_matches: list[MatchResult]
    safety_alerts: list[dict[str, Any]]
    emergency_symptoms: list[dict[str, Any]]
    reported_symptoms: list[SymptomRef]
    reported_risk_factors: list[SymptomRef]
    unknown_symptoms: list[str]
    unknown_risk_factors: list[str]
    summary_text: str
    match_summary: dict[str, int]
    matching_method: dict[str, Any]
    disclaimer: dict[str, Any]


class HealthResponse(BaseModel):
    status: str
    version: str
    knowledge_base: str
    triple_count: int | None = None
