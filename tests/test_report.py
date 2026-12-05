from __future__ import annotations

import asyncio
import json

from brand_namer.client import DemoClient
from brand_namer.generator import run_pipeline
from brand_namer.models import Brief
from brand_namer.report import to_json, to_markdown


def result():
    brief = Brief(
        industry="B2B analytics software",
        positioning="Evidence-first analytics for operations teams.",
        archetype="Sage",
        markets=["United States"],
        languages=["English"],
        length_min=5,
        length_max=12,
        stop_words=["cloud", "data"],
        count_per_territory=3,
    )
    return asyncio.run(run_pipeline(brief, DemoClient(), check_domains=False))


def test_markdown_contains_brief_and_shortlist():
    page = to_markdown(result())
    assert page.startswith("# Naming shortlist")
    assert "## Brief" in page
    assert "## Shortlist" in page
    assert "## Territories" in page
    assert "## Scoring notes" in page


def test_json_round_trip_matches_result():
    payload = json.loads(to_json(result()))
    assert payload["brief"]["industry"] == "B2B analytics software"
    assert len(payload["scored"]) == len(payload["candidates"])
    assert "overall" in payload["scored"][0]["score"]


def test_markdown_handles_pipe_in_rationale():
    pipeline_result = result()
    pipeline_result.scored[0].rationale = "Left | right"
    page = to_markdown(pipeline_result)
    assert "Left | right" not in page
    assert "Left / right" in page
