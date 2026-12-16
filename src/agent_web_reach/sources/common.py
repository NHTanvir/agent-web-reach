"""Shared helpers for adapters."""

from __future__ import annotations

import re
from html import unescape
from typing import Any

from ..envelope import Envelope
from ..extract import clean_text
from ..http import Fetcher


def strip_html(html: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>|</li>", "\n", html or "", flags=re.I)
    return clean_text(unescape(re.sub(r"<[^>]+>", "", text))).strip()


def get_json(f: Fetcher, url: str, headers: dict[str, str] | None = None) -> Any:
    return f.json(url, headers)


def done(
    source: str, url: str, title: str | None, text: str, items: list[dict[str, Any]] | None = None
) -> Envelope:
    return Envelope(ok=True, status=200, source=source, url=url, title=title, text=text, items=items or [])
