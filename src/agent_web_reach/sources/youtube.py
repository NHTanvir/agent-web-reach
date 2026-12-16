from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json


def read(f: Fetcher, url: str) -> Envelope:
    data: Any = get_json(f, f"https://www.youtube.com/oembed?url={quote(url, safe='')}&format=json")
    return done(
        "youtube",
        url,
        data.get("title"),
        f"Channel: {data.get('author_name')} ({data.get('author_url')})\nOnly metadata is available; videos are not downloaded or transcribed.",
    )
