"""Pydantic models shared by the CLI, the web app, and the report layer."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Territory = Literal["metaphorical", "compound", "neologism", "descriptive"]

TERRITORIES: tuple[str, ...] = (
    "metaphorical",
    "compound",
    "neologism",
    "descriptive",
)


class Brief(BaseModel):
    """Input brief. Every field maps to one visible input in the web form."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    industry: str = Field(..., min_length=2, max_length=120)
    positioning: str = Field(..., min_length=10, max_length=1200)
    archetype: str = Field("Sage", min_length=2, max_length=60)
    markets: list[str] = Field(default_factory=lambda: ["United States"])
    languages: list[str] = Field(default_factory=lambda: ["English"])
    length_min: int = Field(5, ge=2, le=20)
    length_max: int = Field(12, ge=3, le=24)
    stop_words: list[str] = Field(default_factory=list)
    count_per_territory: int = Field(8, ge=2, le=20)
    notes: str = Field("", max_length=2000)

    @field_validator("markets", "languages")
    @classmethod
    def non_empty_list(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value and value.strip()]
        if not cleaned:
            raise ValueError("Provide at least one value")
        return cleaned

    @field_validator("stop_words")
    @classmethod
    def clean_stop_words(cls, values: list[str]) -> list[str]:
        return [value.strip().lower() for value in values if value and value.strip()]

    @model_validator(mode="after")
    def validate_lengths(self) -> "Brief":
        if self.length_min > self.length_max:
            raise ValueError("length_min cannot exceed length_max")
        return self


class Candidate(BaseModel):
    name: str = Field(..., min_length=2, max_length=40)
    territory: Territory
    rationale: str = Field("", max_length=600)


class Score(BaseModel):
    pronounceability: int = Field(..., ge=0, le=10)
    memorability: int = Field(..., ge=0, le=10)
    relevance: int = Field(..., ge=0, le=10)
    distinctiveness: int = Field(..., ge=0, le=10)
    linguistic_safety: int = Field(..., ge=0, le=10)
    overall: float = Field(0.0, ge=0, le=10)
    notes: str = Field("", max_length=600)


class ScoredCandidate(BaseModel):
    name: str
    territory: Territory
    rationale: str = ""
    score: Score


class PipelineResult(BaseModel):
    brief: Brief
    candidates: list[Candidate]
    scored: list[ScoredCandidate]
    availability: dict[str, dict[str, str]] = Field(default_factory=dict)
