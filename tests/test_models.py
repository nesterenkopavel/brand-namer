from __future__ import annotations

import pytest
from pydantic import ValidationError

from brand_namer.models import Brief


def valid_brief(**overrides):
    payload = {
        "industry": "B2B analytics software",
        "positioning": "Evidence-first analytics for operations teams.",
        "archetype": "Sage",
        "markets": ["United States"],
        "languages": ["English"],
        "length_min": 5,
        "length_max": 12,
        "stop_words": ["Cloud", " DATA "],
        "count_per_territory": 6,
    }
    payload.update(overrides)
    return Brief(**payload)


def test_brief_normalizes_stop_words():
    brief = valid_brief()
    assert brief.stop_words == ["cloud", "data"]


def test_brief_rejects_inverted_length_range():
    with pytest.raises(ValidationError):
        valid_brief(length_min=12, length_max=5)


def test_brief_rejects_empty_market_list():
    with pytest.raises(ValidationError):
        valid_brief(markets=["  "])


def test_brief_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        valid_brief(unexpected="value")


def test_brief_requires_substantial_positioning():
    with pytest.raises(ValidationError):
        valid_brief(positioning="short")
