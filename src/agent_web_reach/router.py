"""Map a URL to a source adapter."""

from __future__ import annotations

import re
from urllib.parse import urlsplit


def route(url: str) -> str:
    p = urlsplit(url)
    host = (p.hostname or "").lower().removeprefix("www.")
    path = p.path
    if host == "github.com" and len([s for s in path.split("/") if s]) >= 2:
        return "github"
    if host == "news.ycombinator.com" and "item" in path:
        return "hn"
    if host == "stackoverflow.com" or host.endswith(".stackexchange.com"):
        return "stackexchange" if re.search(r"/(?:questions|q)/\d+", path) else "web"
    if host in {"arxiv.org", "export.arxiv.org"} and re.match(r"/(abs|pdf)/", path):
        return "arxiv"
    if host.endswith(".wikipedia.org") and path.startswith("/wiki/"):
        return "wikipedia"
    if host == "bsky.app" and "/post/" in path:
        return "bluesky"
    if host in {"youtube.com", "m.youtube.com", "youtu.be"} and (
        path.startswith("/watch") or host == "youtu.be" or path.startswith("/shorts")
    ):
        return "youtube"
    if re.search(r"/@[^/]+/\d+$", path):
        return "mastodon"
    if re.search(r"\.(?:rss|atom|xml)$|/feed/?$|/rss/?$", path):
        return "rss"
    return "web"
