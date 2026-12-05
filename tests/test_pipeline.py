from __future__ import annotations

import asyncio

from brand_namer.client import DemoClient
from brand_namer.generator import (
    clean_candidates,
    generate_candidates,
    run_pipeline,
    score_candidates,
)
from brand_namer.models import Brief, Candidate


def make_brief():
    return Brief(
        industry="B2B analytics software",
        positioning="Evidence-first analytics for operations teams.",
        archetype="Sage",
        markets=["United States"],
        languages=["English"],
        length_min=5,
        length_max=12,
        stop_words=["cloud", "data"],
        count_per_territory=6,
    )


def test_demo_pipeline_covers_four_territories():
    result = asyncio.run(
        run_pipeline(make_brief(), DemoClient(), check_domains=False)
    )
    assert {item.territory for item in result.candidates} == {
        "metaphorical",
        "compound",
        "neologism",
        "descriptive",
    }
    assert len(result.scored) == len(result.candidates)
    assert result.availability == {}


def test_shortlist_is_sorted_by_score():
    result = asyncio.run(
        run_pipeline(make_brief(), DemoClient(), check_domains=False)
    )
    scores = [item.score.overall for item in result.scored]
    assert scores == sorted(scores, reverse=True)


def test_clean_candidates_drops_duplicates_and_stop_words():
    brief = make_brief()
    raw = [
        Candidate(name="Veltora", territory="neologism"),
        Candidate(name="veltora", territory="neologism"),
        Candidate(name="Cloudline", territory="compound"),
        Candidate(name="A1", territory="metaphorical"),
        Candidate(name="Northstar", territory="metaphorical"),
    ]
    cleaned = clean_candidates(raw, brief)
    assert [item.name for item in cleaned] == ["Veltora", "Northstar"]


def test_generate_and_score_are_reusable():
    brief = make_brief()
    client = DemoClient()
    candidates = asyncio.run(generate_candidates(brief, client))
    scored = asyncio.run(score_candidates(brief, candidates, client))
    assert len(scored) == len(candidates)
    assert all(item.score.overall > 0 for item in scored)
