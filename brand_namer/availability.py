"""Fast DNS availability checks for candidate domains.

A DNS lookup is a signal, not a purchase check. A name with no A/AAAA record may
still be registered, premium-priced, or reserved. The report always says so.
"""

from __future__ import annotations

import asyncio
import re
import socket
from typing import Callable, Iterable, Optional

TLDS = ("com", "ai", "io")
STATUS_RESOLVES = "resolves"
STATUS_FREE = "no_record"
STATUS_TIMEOUT = "timeout"
STATUS_UNKNOWN = "unknown"


def slugify(name: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "", name.lower())
    return value[:63]


def _resolves(host: str) -> bool:
    socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return True


async def _check_host(
    host: str,
    resolver: Callable[[str], bool],
    timeout: float,
) -> str:
    try:
        found = await asyncio.wait_for(
            asyncio.to_thread(resolver, host), timeout=timeout
        )
    except asyncio.TimeoutError:
        return STATUS_TIMEOUT
    except socket.gaierror:
        return STATUS_FREE
    except OSError:
        return STATUS_UNKNOWN
    return STATUS_RESOLVES if found else STATUS_FREE


async def check_availability(
    names: Iterable[str],
    *,
    tlds: tuple[str, ...] = TLDS,
    resolver: Optional[Callable[[str], bool]] = None,
    timeout: float = 2.5,
    concurrency: int = 8,
) -> dict[str, dict[str, str]]:
    resolver = resolver or _resolves
    semaphore = asyncio.Semaphore(concurrency)
    by_slug: dict[str, str] = {}
    for name in names:
        slug = slugify(name)
        if slug and slug not in by_slug:
            by_slug[slug] = name
    unique = list(by_slug.values())

    async def check_name(name: str) -> tuple[str, dict[str, str]]:
        results: dict[str, str] = {}
        for tld in tlds:
            host = f"{slugify(name)}.{tld}"
            async with semaphore:
                results[tld] = await _check_host(host, resolver, timeout)
        return name, results

    pairs = await asyncio.gather(*(check_name(name) for name in unique))
    return dict(pairs)
