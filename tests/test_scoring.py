from __future__ import annotations

import pytest

from brand_namer.models import Brief
from brand_namer.scoring import score_name, weighted_overall


@pytest.fixture
def brief():
    return Brief(
        industry="Specialty coffee subscription",
        positioning="A curious way to explore small roasters.",
        archetype="Explorer",
        markets=["United States"],
        languages=["English"],
        length_min=5,
        length_max=12,
        stop_words=["coffee", "bean"],
    )


def test_scores_stay_in_range(brief):
    for name in ("Veltora", "Northstar", "Fieldnote", "Signal"):
        score = score_name(name, brief, "neologism")
        for value in (
            score.pronounceability,
            score.memorability,
            score.relevance,
            score.distinctiveness,
            score.linguistic_safety,
        ):
            assert 0 <= value <= 10


def test_stop_word_reduces_safety(brief):
    clean = score_name("Veltora", brief, "neologism")
    blocked = score_name("Beanline", brief, "compound")
    assert blocked.linguistic_safety < clean.linguistic_safety


def test_overall_is_weighted(brief):
    score = score_name("Veltora", brief, "neologism")
    expected = round(
        score.pronounceability * 0.20
        + score.memorability * 0.25
        + score.relevance * 0.25
        + score.distinctiveness * 0.20
        + score.linguistic_safety * 0.10,
        2,
    )
    assert score.overall == expected
    assert weighted_overall(score) == expected
