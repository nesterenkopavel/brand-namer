"""Deterministic heuristic scoring used offline and as a fallback.

The LLM produces the five dimensions; this module computes the weighted total
and provides a transparent baseline when a model response is incomplete.
"""

from __future__ import annotations

import re

from .models import Brief, Score

VOWELS = set("aeiouy")
WEIGHTS = {
    "pronounceability": 0.20,
    "memorability": 0.25,
    "relevance": 0.25,
    "distinctiveness": 0.20,
    "linguistic_safety": 0.10,
}


def _clamp(value: float) -> int:
    return int(max(0, min(10, round(value))))


def _letters(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def _syllables(name: str) -> int:
    groups = re.findall(r"[aeiouy]+", name.lower())
    return max(1, len(groups))


def _longest_consonant_run(name: str) -> int:
    runs = re.findall(r"[^aeiouy\W]+", name.lower())
    return max((len(run) for run in runs), default=0)


def weighted_overall(score: Score) -> float:
    total = sum(getattr(score, key) * weight for key, weight in WEIGHTS.items())
    return round(total, 2)


def score_name(name: str, brief: Brief, territory: str) -> Score:
    """Produce a 0-10 baseline score from observable properties of the name."""
    letters = _letters(name)
    length = len(letters)
    syllables = _syllables(name)
    consonant_run = _longest_consonant_run(name)
    stop_hit = any(word and word in name.lower() for word in brief.stop_words)

    pronounceability = 10 - abs(length - 8) * 0.55
    pronounceability -= max(0, consonant_run - 3) * 1.3
    pronounceability -= max(0, syllables - 4) * 0.8

    memorability = 10 - abs(length - 7) * 0.35
    memorability += 1 if syllables in (2, 3) else -0.5
    memorability -= 1 if length > 12 else 0

    relevance = 7.5
    if brief.industry.lower().split()[0] in name.lower():
        relevance += 0.5

    territory_bonus = {
        "neologism": 1.5,
        "compound": 1.0,
        "metaphorical": 0.5,
        "descriptive": 0.0,
    }
    distinctiveness = 7 + territory_bonus.get(territory, 0.0)
    distinctiveness -= 1 if length < 5 else 0

    safety = 5 if stop_hit else 9

    score = Score(
        pronounceability=_clamp(pronounceability),
        memorability=_clamp(memorability),
        relevance=_clamp(relevance),
        distinctiveness=_clamp(distinctiveness),
        linguistic_safety=_clamp(safety),
        notes="Heuristic baseline; confirm with the linguistic review.",
    )
    return score.model_copy(update={"overall": weighted_overall(score)})
