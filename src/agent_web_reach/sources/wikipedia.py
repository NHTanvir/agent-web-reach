from __future__ import annotations

from typing import Any
from urllib.parse import quote, unquote, urlsplit

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json


def read(f: Fetcher, url: str) -> Envelope:
    parts = urlsplit(url)
    lang = (parts.hostname or "en.wikipedia.org").split(".")[0]
    if not parts.path.startswith("/wiki/"):
        raise ValueError("not a Wikipedia article URL")
    title = unquote(parts.path[len("/wiki/") :])
    data: Any = get_json(
        f,
        f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&redirects=1&format=json&titles={quote(title)}",
    )
    page = next(iter(data["query"]["pages"].values()))
    if "missing" in page:
        raise ConnectionError("article not found")
    return done("wikipedia", url, page["title"], page.get("extract", ""))


def search(f: Fetcher, q: str, lang: str = "en") -> Envelope:
    data: Any = get_json(
        f,
        f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch={quote(q)}&format=json&srlimit=10",
    )
    items = [
        {
            "title": h["title"],
            "url": f"https://{lang}.wikipedia.org/wiki/{quote(h['title'].replace(' ', '_'))}",
            "snippet": h["snippet"].replace('<span class="searchmatch">', "").replace("</span>", ""),
        }
        for h in data["query"]["search"]
    ]
    return done("wikipedia", f"https://{lang}.wikipedia.org/", f"Wikipedia results for {q}", "", items)
