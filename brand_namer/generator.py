"""Pipeline orchestration: generate, clean, score, and optionally check domains."""

from __future__ import annotations

import re

from .availability import check_availability
from .client import NamerClient
from .models import Brief, Candidate, PipelineResult, ScoredCandidate
from .scoring import score_name, weighted_overall

TERRITORY_LABELS = {
    "metaphorical": "Metaphorical",
    "compound": "Compound",
    "neologism": "Neologism",
    "descriptive": "Descriptive",
}


def _letters(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def _acceptable(candidate: Candidate, brief: Brief) -> bool:
    letters = _letters(candidate.name)
    if not (brief.length_min <= len(letters) <= brief.length_max):
        return False
    lowered = candidate.name.lower()
    return not any(word and word in lowered for word in brief.stop_words)


def clean_candidates(candidates: list[Candidate], brief: Brief) -> list[Candidate]:
    seen: set[str] = set()
    cleaned: list[Candidate] = []
    for candidate in candidates:
        name = candidate.name.strip()
        key = name.lower()
        if not name or key in seen or not _acceptable(candidate, brief):
            continue
        seen.add(key)
        cleaned.append(candidate.model_copy(update={"name": name}))
    return cleaned


async def generate_candidates(
    brief: Brief, client: NamerClient
) -> list[Candidate]:
    raw = await client.candidates(brief, brief.count_per_territory)
    candidates = clean_candidates(raw, brief)
    if not candidates:
        raise ValueError("No candidate survived the brief constraints")
    return candidates


async def score_candidates(
    brief: Brief, candidates: list[Candidate], client: NamerClient
) -> list[ScoredCandidate]:
    raw_scores = await client.score(brief, candidates)
    scored: list[ScoredCandidate] = []
    for candidate in candidates:
        score = raw_scores.get(candidate.name.lower())
        if score is None:
            score = score_name(candidate.name, brief, candidate.territory)
        score = score.model_copy(update={"overall": weighted_overall(score)})
        scored.append(
            ScoredCandidate(
                name=candidate.name,
                territory=candidate.territory,
                rationale=candidate.rationale,
                score=score,
            )
        )
    scored.sort(key=lambda item: (-item.score.overall, item.name.lower()))
    return scored


async def run_pipeline(
    brief: Brief,
    client: NamerClient,
    *,
    check_domains: bool = True,
) -> PipelineResult:
    candidates = await generate_candidates(brief, client)
    scored = await score_candidates(brief, candidates, client)
    availability = {}
    if check_domains:
        availability = await check_availability([item.name for item in candidates])
    return PipelineResult(
        brief=brief,
        candidates=candidates,
        scored=scored,
        availability=availability,
    )
