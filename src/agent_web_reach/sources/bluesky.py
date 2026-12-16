from __future__ import annotations

import re
from typing import Any

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json

API = "https://public.api.bsky.app/xrpc"


def read(f: Fetcher, url: str) -> Envelope:
    m = re.search(r"bsky\.app/profile/([^/]+)/post/([\w]+)", url)
    if not m:
        raise ValueError("not a Bluesky post URL")
    handle, rkey = m.groups()
    did = (
        handle
        if handle.startswith("did:")
        else get_json(f, f"{API}/com.atproto.identity.resolveHandle?handle={handle}")["did"]
    )
    thread: Any = get_json(
        f, f"{API}/app.bsky.feed.getPostThread?uri=at://{did}/app.bsky.feed.post/{rkey}&depth=4"
    )["thread"]

    def line(node: Any, depth: int) -> list[str]:
        post = node.get("post")
        if not post:
            return []
        out = [
            "  " * depth
            + f"- **@{post['author']['handle']}**: {post['record'].get('text', '')}".replace("\n", " ")
        ]
        for r in node.get("replies", [])[:10]:
            out += line(r, depth + 1)
        return out

    return done("bluesky", url, f"Post by @{thread['post']['author']['handle']}", "\n".join(line(thread, 0)))
