from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json, strip_html

FB = "https://hacker-news.firebaseio.com/v0"
MAX_COMMENTS = 40


def read(f: Fetcher, url: str) -> Envelope:
    m = re.search(r"[?&]id=(\d+)", url)
    if not m:
        raise ValueError("not a Hacker News item URL")
    count = [0]

    def walk(item_id: int, depth: int) -> list[str]:
        if count[0] >= MAX_COMMENTS or depth > 4:
            return []
        item: Any = get_json(f, f"{FB}/item/{item_id}.json")
        if not item or item.get("deleted") or item.get("dead"):
            return []
        count[0] += 1
        line = (
            "  " * depth
            + f"- **{item.get('by', '?')}**: "
            + strip_html(item.get("text", "")).replace("\n", " ")
        )
        out = [line]
        for kid in item.get("kids", [])[:10]:
            out += walk(kid, depth + 1)
        return out

    root: Any = get_json(f, f"{FB}/item/{m.group(1)}.json")
    if not root:
        raise ConnectionError("item not found")
    lines = [strip_html(root.get("text", ""))] if root.get("text") else []
    if root.get("url"):
        lines.append(f"Link: {root['url']}")
    lines.append(
        f"{root.get('score', 0)} points by {root.get('by')}, {root.get('descendants', 0)} comments\n"
    )
    for kid in root.get("kids", [])[:10]:
        lines += walk(kid, 0)
    return done("hn", url, root.get("title"), "\n".join(lines))


def search(f: Fetcher, q: str) -> Envelope:
    data: Any = get_json(
        f, f"https://hn.algolia.com/api/v1/search?query={quote(q)}&tags=story&hitsPerPage=10"
    )
    items = [
        {
            "title": h.get("title"),
            "url": f"https://news.ycombinator.com/item?id={h['objectID']}",
            "snippet": f"{h.get('points', 0)} points, {h.get('num_comments', 0)} comments",
        }
        for h in data["hits"]
    ]
    return done("hn", "https://hn.algolia.com/", f"Hacker News results for {q}", "", items)
