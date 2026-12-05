from __future__ import annotations

import asyncio

from brand_namer.availability import check_availability, slugify


def test_slugify_removes_spaces_and_symbols():
    assert slugify("Studio Signal") == "studiosignal"
    assert slugify("North-Star!") == "northstar"


def test_check_availability_maps_dns_results():
    def resolver(host):
        return host.startswith("taken.com")

    result = asyncio.run(
        check_availability(["Taken", "Free"], resolver=resolver)
    )
    assert result["Taken"]["com"] == "resolves"
    assert result["Taken"]["ai"] == "no_record"
    assert result["Free"]["io"] == "no_record"


def test_check_availability_deduplicates_names():
    def resolver(host):
        return False

    result = asyncio.run(
        check_availability(["Same", "same", "SAME"], resolver=resolver)
    )
    assert len(result) == 1
