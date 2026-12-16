from __future__ import annotations

import xml.etree.ElementTree as ET

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, strip_html

ATOM = "{http://www.w3.org/2005/Atom}"


def parse(xml: str) -> tuple[str, list[dict[str, str]]]:
    root = ET.fromstring(xml)
    items: list[dict[str, str]] = []
    if root.tag.endswith("rss") or root.find("channel") is not None:
        ch = root.find("channel")
        title = (ch.findtext("title") if ch is not None else "") or ""
        for it in (ch.findall("item") if ch is not None else [])[:30]:
            items.append(
                {
                    "title": strip_html(it.findtext("title") or ""),
                    "url": (it.findtext("link") or "").strip(),
                    "snippet": strip_html(it.findtext("description") or "")[:200],
                }
            )
        return title, items
    title = root.findtext(f"{ATOM}title") or ""
    for e in root.findall(f"{ATOM}entry")[:30]:
        link = e.find(f"{ATOM}link")
        items.append(
            {
                "title": strip_html(e.findtext(f"{ATOM}title") or ""),
                "url": (link.get("href") if link is not None else "") or "",
                "snippet": strip_html(e.findtext(f"{ATOM}summary") or e.findtext(f"{ATOM}content") or "")[
                    :200
                ],
            }
        )
    return title, items


def read(f: Fetcher, url: str) -> Envelope:
    r = f.get(url, {"Accept": "application/rss+xml, application/atom+xml, application/xml"})
    if r.status >= 400:
        raise ConnectionError(f"HTTP {r.status}")
    title, items = parse(r.text())
    return done("rss", url, title, "", items)
