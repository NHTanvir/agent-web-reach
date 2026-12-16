"""Web search through a backend you configure. Search-engine pages are never scraped."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import quote

from .envelope import Envelope, failure
from .http import Fetcher
from .sources.common import done


def backend() -> str | None:
    if os.environ.get("AWR_SEARXNG_URL"):
        return "searxng"
    if os.environ.get("BRAVE_API_KEY"):
        return "brave"
    if os.environ.get("TAVILY_API_KEY"):
        return "tavily"
    return None


def web(f: Fetcher, q: str) -> Envelope:
    which = backend()
    if which is None:
        return failure(
            "search",
            "",
            "no search backend configured. Set AWR_SEARXNG_URL (your SearXNG instance), BRAVE_API_KEY or TAVILY_API_KEY.",
        )
    items: list[dict[str, Any]]
    if which == "searxng":
        base = os.environ["AWR_SEARXNG_URL"].rstrip("/")
        data: Any = f.json(f"{base}/search?q={quote(q)}&format=json")
        items = [
            {"title": r.get("title"), "url": r.get("url"), "snippet": (r.get("content") or "")[:200]}
            for r in data.get("results", [])[:10]
        ]
    elif which == "brave":
        data = f.json(
            f"https://api.search.brave.com/res/v1/web/search?q={quote(q)}&count=10",
            {"X-Subscription-Token": os.environ["BRAVE_API_KEY"]},
        )
        items = [
            {"title": r.get("title"), "url": r.get("url"), "snippet": (r.get("description") or "")[:200]}
            for r in data.get("web", {}).get("results", [])
        ]
    else:
        r = f.get(
            "https://api.tavily.com/search",
            {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {os.environ['TAVILY_API_KEY']}",
                "Accept": "application/json",
            },
            data=json.dumps({"query": q, "max_results": 10}).encode(),
            cache=False,
        )
        if r.status >= 400:
            return failure("search", "", f"Tavily returned HTTP {r.status}", r.status)
        items = [
            {"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:200]}
            for x in json.loads(r.body).get("results", [])
        ]
    return done("search", "", f"{which} results for {q}", "", items)
