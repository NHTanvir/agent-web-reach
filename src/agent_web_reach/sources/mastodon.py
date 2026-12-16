from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json, strip_html


def read(f: Fetcher, url: str) -> Envelope:
    parts = urlsplit(url)
    m = re.search(r"/@[^/]+/(\d+)$", parts.path)
    if not m:
        raise ValueError("not a Mastodon status URL")
    base = f"{parts.scheme}://{parts.netloc}/api/v1/statuses/{m.group(1)}"
    status: Any = get_json(f, base)
    ctx: Any = get_json(f, f"{base}/context")
    lines = [f"**@{status['account']['acct']}**: {strip_html(status['content'])}"]
    for r in ctx.get("descendants", [])[:30]:
        lines.append(f"- **@{r['account']['acct']}**: {strip_html(r['content'])}")
    return done("mastodon", url, f"Post by @{status['account']['acct']}", "\n".join(lines))
