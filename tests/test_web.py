from __future__ import annotations

from fastapi.testclient import TestClient

from brand_namer.web import create_app


def payload():
    return {
        "industry": "B2B analytics software",
        "positioning": "Evidence-first analytics for operations teams.",
        "archetype": "Sage",
        "markets": ["United States"],
        "languages": ["English"],
        "length_min": 5,
        "length_max": 12,
        "stop_words": ["cloud", "data"],
        "count_per_territory": 3,
        "notes": "",
    }


def test_index_renders_form():
    client = TestClient(create_app(offline=True))
    response = client.get("/")
    assert response.status_code == 200
    assert "brand-namer" in response.text


def test_generate_returns_shortlist_and_markdown():
    client = TestClient(create_app(offline=True))
    response = client.post("/api/generate?check_domains=false", json=payload())
    assert response.status_code == 200
    body = response.json()
    assert len(body["result"]["scored"]) > 0
    assert body["markdown"].startswith("# Naming shortlist")


def test_invalid_brief_returns_400():
    client = TestClient(create_app(offline=True))
    body = payload()
    body["length_min"] = 15
    body["length_max"] = 5
    response = client.post("/api/generate?check_domains=false", json=body)
    assert response.status_code == 422 or response.status_code == 400
