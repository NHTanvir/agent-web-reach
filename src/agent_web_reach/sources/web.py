from __future__ import annotations

import re

from ..envelope import Envelope, failure
from ..extract import to_markdown
from ..http import Fetcher
from . import rss

JS_HINT = re.compile(r"enable javascript|requires javascript|<noscript>", re.I)


def read(f: Fetcher, url: str) -> Envelope:
    r = f.get(
        url, {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8"}, robots=True
    )
    ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
    if r.status >= 400:
        return failure("web", url, f"HTTP {r.status}", r.status)
    if ctype in {
        "application/rss+xml",
        "application/atom+xml",
        "text/xml",
        "application/xml",
    } or r.body.lstrip()[:5] in (b"<?xml", b"<rss ", b"<feed"):
        return rss.read(f, url)
    if ctype.startswith("text/plain") or ctype == "text/markdown":
        return Envelope(ok=True, status=r.status, source="web", url=r.url, text=r.text())
    if ctype and not (ctype.startswith("text/") or "html" in ctype or "xml" in ctype or "json" in ctype):
        return failure("web", url, f"not a text page (content-type {ctype})", r.status)
    if "json" in ctype:
        return Envelope(ok=True, status=r.status, source="web", url=r.url, text=r.text())
    title, text = to_markdown(r.text())
    if len(text) < 80 and JS_HINT.search(r.text()):
        return failure(
            "web",
            url,
            "this page needs JavaScript to show its content; no JavaScript rendering is available",
            r.status,
        )
    return Envelope(ok=True, status=r.status, source="web", url=r.url, title=title, text=text)
