from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

from ..envelope import Envelope
from ..http import Fetcher
from .common import done

NS = {"a": "http://www.w3.org/2005/Atom"}
API = "https://export.arxiv.org/api/query"


def parse(xml: str) -> list[dict[str, str]]:
    root = ET.fromstring(xml)
    out = []
    for e in root.findall("a:entry", NS):
        link = (e.findtext("a:id", "", NS) or "").strip()
        out.append(
            {
                "title": " ".join((e.findtext("a:title", "", NS) or "").split()),
                "url": link,
                "summary": " ".join((e.findtext("a:summary", "", NS) or "").split()),
                "authors": ", ".join(a.findtext("a:name", "", NS) or "" for a in e.findall("a:author", NS)),
                "published": e.findtext("a:published", "", NS) or "",
            }
        )
    return out


def read(f: Fetcher, url: str) -> Envelope:
    m = re.search(r"arxiv\.org/(?:abs|pdf)/([\w./-]+?)(?:\.pdf)?(?:v\d+)?$", url.split("?")[0])
    if not m:
        raise ValueError("not an arXiv abs or pdf URL")
    r = f.get(f"{API}?id_list={m.group(1)}", {"Accept": "application/atom+xml"})
    entries = parse(r.text())
    if r.status >= 400 or not entries or not entries[0]["title"]:
        raise ConnectionError("paper not found")
    e = entries[0]
    return done(
        "arxiv",
        url,
        e["title"],
        f"{e['authors']} ({e['published'][:10]})\n\n{e['summary']}\n\nPDF: https://arxiv.org/pdf/{m.group(1)}",
    )


def search(f: Fetcher, q: str) -> Envelope:
    r = f.get(f"{API}?search_query=all:{quote(q)}&max_results=10", {"Accept": "application/atom+xml"})
    items = [
        {"title": e["title"], "url": e["url"], "snippet": f"{e['authors']}: {e['summary'][:140]}"}
        for e in parse(r.text())
    ]
    return done("arxiv", API, f"arXiv results for {q}", "", items)
