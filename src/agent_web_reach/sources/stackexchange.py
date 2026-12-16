from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import quote, urlsplit

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json, strip_html

API = "https://api.stackexchange.com/2.3"


def site_of(url: str) -> str:
    host = urlsplit(url).hostname or ""
    return "stackoverflow" if host.endswith("stackoverflow.com") else host.removesuffix(".stackexchange.com")


def key() -> str:
    return f"&key={os.environ['STACKEXCHANGE_KEY']}" if os.environ.get("STACKEXCHANGE_KEY") else ""


def read(f: Fetcher, url: str) -> Envelope:
    m = re.search(r"/(?:questions|q)/(\d+)", url)
    if not m:
        raise ValueError("not a Stack Exchange question URL")
    site = site_of(url)
    q: Any = get_json(f, f"{API}/questions/{m.group(1)}?site={site}&filter=withbody{key()}")
    a: Any = get_json(
        f, f"{API}/questions/{m.group(1)}/answers?site={site}&filter=withbody&sort=votes&order=desc{key()}"
    )
    if not q["items"]:
        raise ConnectionError("question not found")
    item = q["items"][0]
    out = [strip_html(item["body"])]
    for ans in sorted(a["items"], key=lambda x: -x["score"]):
        out += [
            "",
            f"--- Answer (score {ans['score']}{', accepted' if ans.get('is_accepted') else ''}):",
            strip_html(ans["body"]),
        ]
    return done("stackexchange", url, strip_html(item["title"]), "\n".join(out))


def search(f: Fetcher, q: str, site: str = "stackoverflow") -> Envelope:
    data: Any = get_json(
        f, f"{API}/search/advanced?q={quote(q)}&site={site}&order=desc&sort=relevance&pagesize=10{key()}"
    )
    items = [
        {
            "title": strip_html(i["title"]),
            "url": i["link"],
            "snippet": f"score {i['score']}, {i['answer_count']} answers",
        }
        for i in data["items"]
    ]
    return done("stackexchange", f"{API}/search/advanced", f"Stack Exchange results for {q}", "", items)
