"""Model clients: the real xAI adapter and a deterministic offline client."""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Optional, Protocol

from .models import Brief, Candidate, TERRITORIES, Score
from .scoring import score_name, weighted_overall

SYSTEM_PROMPT = (
    "You are a senior brand naming strategist. You generate distinctive names "
    "that fit a written brief, and you evaluate them honestly. Never claim that "
    "a name is legally available or that a domain is free. Return only valid "
    "JSON matching the requested schema."
)

TERRITORY_GUIDANCE = {
    "metaphorical": "Evocative words or images connected to the positioning.",
    "compound": "Two real words joined into a readable new whole.",
    "neologism": "Invented but pronounceable words with no obvious dictionary meaning.",
    "descriptive": "Clear, literal names that explain the offer or audience.",
}

CANDIDATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "territory": {"type": "string", "enum": list(TERRITORIES)},
                    "rationale": {"type": "string"},
                },
                "required": ["name", "territory", "rationale"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["candidates"],
    "additionalProperties": False,
}

SCORE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "pronounceability": {"type": "integer", "minimum": 0, "maximum": 10},
                    "memorability": {"type": "integer", "minimum": 0, "maximum": 10},
                    "relevance": {"type": "integer", "minimum": 0, "maximum": 10},
                    "distinctiveness": {"type": "integer", "minimum": 0, "maximum": 10},
                    "linguistic_safety": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 10,
                    },
                    "notes": {"type": "string"},
                },
                "required": [
                    "name",
                    "pronounceability",
                    "memorability",
                    "relevance",
                    "distinctiveness",
                    "linguistic_safety",
                    "notes",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["scores"],
    "additionalProperties": False,
}


class NamerClient(Protocol):
    async def candidates(self, brief: Brief, count: int) -> list[Candidate]:
        ...

    async def score(
        self, brief: Brief, candidates: list[Candidate]
    ) -> dict[str, Score]:
        ...


def _strip_fence(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _schema_unsupported(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        marker in message
        for marker in ("response_format", "json_schema", "structured output")
    )


class GrokClient:
    """xAI adapter using the official OpenAI Python client."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 90.0,
    ):
        from openai import AsyncOpenAI

        key = api_key or os.getenv("XAI_API_KEY")
        if not key:
            raise RuntimeError("Set XAI_API_KEY or use the offline client")
        self.model = model or os.getenv("XAI_MODEL", "grok-3-mini")
        self.client = AsyncOpenAI(
            api_key=key,
            base_url=base_url or os.getenv("XAI_BASE_URL", "https://api.x.ai/v1"),
            timeout=timeout,
            max_retries=2,
        )

    async def _complete_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        schema_name: str,
        temperature: float,
    ) -> dict[str, Any]:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                temperature=temperature,
                messages=messages,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "schema": schema,
                        "strict": True,
                    },
                },
            )
        except Exception as error:
            if not _schema_unsupported(error):
                raise
            response = await self.client.chat.completions.create(
                model=self.model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system + " Return one JSON object."},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
            )

        content = response.choices[0].message.content or ""
        try:
            payload = json.loads(_strip_fence(content))
        except json.JSONDecodeError as error:
            raise RuntimeError("The model did not return valid JSON") from error
        if not isinstance(payload, dict):
            raise RuntimeError("The model returned JSON with an unexpected shape")
        return payload

    def _candidate_prompt(self, brief: Brief, count: int) -> str:
        territories = "\n".join(
            f"- {name}: {guidance}" for name, guidance in TERRITORY_GUIDANCE.items()
        )
        return (
            f"Industry: {brief.industry}\n"
            f"Positioning: {brief.positioning}\n"
            f"Brand archetype: {brief.archetype}\n"
            f"Target markets: {', '.join(brief.markets)}\n"
            f"Languages: {', '.join(brief.languages)}\n"
            f"Name length: {brief.length_min}-{brief.length_max} letters\n"
            f"Stop words: {', '.join(brief.stop_words) or 'none'}\n"
            f"Extra brief notes: {brief.notes or 'none'}\n\n"
            f"Generate exactly {count} names in each of these territories:\n"
            f"{territories}\n\n"
            "Keep names pronounceable for the listed languages, avoid the stop "
            "words, and give a one-sentence rationale per name. Do not repeat a "
            "name across territories."
        )

    async def candidates(self, brief: Brief, count: int) -> list[Candidate]:
        payload = await self._complete_json(
            system=SYSTEM_PROMPT,
            user=self._candidate_prompt(brief, count),
            schema=CANDIDATE_SCHEMA,
            schema_name="candidate_list",
            temperature=0.9,
        )
        result: list[Candidate] = []
        for raw in payload.get("candidates", []):
            try:
                result.append(Candidate.model_validate(raw))
            except Exception:
                continue
        return result

    async def score(
        self, brief: Brief, candidates: list[Candidate]
    ) -> dict[str, Score]:
        listing = "\n".join(
            f"- {item.name} ({item.territory}): {item.rationale}"
            for item in candidates
        )
        prompt = (
            f"Brief:\nIndustry: {brief.industry}\nPositioning: {brief.positioning}\n"
            f"Archetype: {brief.archetype}\nMarkets: {', '.join(brief.markets)}\n"
            f"Languages: {', '.join(brief.languages)}\n"
            f"Stop words: {', '.join(brief.stop_words) or 'none'}\n\n"
            f"Candidates:\n{listing}\n\n"
            "Score every candidate from 0 to 10 on pronounceability, memorability, "
            "relevance to the brief, distinctiveness, and linguistic safety in the "
            "listed languages. Linguistic safety means no negative, awkward, or "
            "unintended meaning. Return every name exactly once."
        )
        payload = await self._complete_json(
            system=SYSTEM_PROMPT,
            user=prompt,
            schema=SCORE_SCHEMA,
            schema_name="score_list",
            temperature=0.2,
        )
        scores: dict[str, Score] = {}
        for raw in payload.get("scores", []):
            if not isinstance(raw, dict):
                continue
            name = str(raw.get("name", "")).strip().lower()
            if not name:
                continue
            try:
                score = Score(
                    pronounceability=int(raw.get("pronounceability", 0)),
                    memorability=int(raw.get("memorability", 0)),
                    relevance=int(raw.get("relevance", 0)),
                    distinctiveness=int(raw.get("distinctiveness", 0)),
                    linguistic_safety=int(raw.get("linguistic_safety", 0)),
                    notes=str(raw.get("notes", "")),
                )
            except Exception:
                continue
            scores[name] = score.model_copy(
                update={"overall": weighted_overall(score)}
            )
        return scores


class DemoClient:
    """Deterministic client for tests, examples, and offline demos."""

    BANKS = {
        "metaphorical": [
            "Northstar",
            "Harborline",
            "Kindred",
            "Meridian",
            "Lantern",
            "Compass",
            "Beacon",
            "Grove",
            "Atlas",
            "Ember",
        ],
        "compound": [
            "Fieldnote",
            "Brightpath",
            "Clearframe",
            "Northloop",
            "Trueform",
            "Openline",
            "Signalworks",
            "Nextchapter",
            "Commonthread",
            "Daybreak",
        ],
        "neologism": [
            "Veltora",
            "Nuvia",
            "Lumeno",
            "Aveniq",
            "Kestrela",
            "Orbita",
            "Solvane",
            "Marivo",
            "Teralis",
            "Novira",
        ],
        "descriptive": [
            "Signal",
            "Frame",
            "Plainworks",
            "Craftline",
            "Northstudio",
            "ClearMethod",
            "Fieldworks",
            "Brightwork",
            "CalmSystems",
            "OpenFrame",
        ],
    }

    def _offset(self, brief: Brief) -> int:
        seed = "|".join(
            [brief.industry, brief.positioning, brief.archetype]
            + brief.markets
            + brief.languages
        )
        digest = hashlib.sha256(seed.encode("utf-8")).digest()
        return digest[0] % 10

    async def candidates(self, brief: Brief, count: int) -> list[Candidate]:
        offset = self._offset(brief)
        result: list[Candidate] = []
        for territory in TERRITORIES:
            bank = self.BANKS[territory]
            picked = [
                bank[(offset + index) % len(bank)]
                for index in range(min(count, len(bank)))
            ]
            for name in picked:
                result.append(
                    Candidate(
                        name=name,
                        territory=territory,
                        rationale=(
                            f"{TERRITORY_GUIDANCE[territory]} "
                            f"Written for {brief.industry.lower()} and the "
                            f"{brief.archetype.lower()} archetype."
                        ),
                    )
                )
        return result

    async def score(
        self, brief: Brief, candidates: list[Candidate]
    ) -> dict[str, Score]:
        return {
            candidate.name.lower(): score_name(
                candidate.name, brief, candidate.territory
            )
            for candidate in candidates
        }


def create_client(offline: bool = False) -> NamerClient:
    if offline or os.getenv("BRAND_NAMER_OFFLINE") == "1":
        return DemoClient()
    return GrokClient()
