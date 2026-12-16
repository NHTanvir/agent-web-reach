"""One result shape for every source. ok:false always carries a reason."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

FENCE = "untrusted-web-content"


@dataclass
class Envelope:
    ok: bool
    status: int
    source: str
    url: str
    title: str | None = None
    text: str = ""
    items: list[dict[str, Any]] = field(default_factory=list)
    fetched_at: str = field(default_factory=lambda: datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    truncated: bool = False
    error: str | None = None

    def clip(self, max_chars: int) -> Envelope:
        if len(self.text) > max_chars:
            self.text = self.text[:max_chars].rstrip() + "\n…(truncated)"
            self.truncated = True
        return self

    def to_json(self) -> str:
        data = asdict(self)
        if self.ok:
            data.pop("error")
        return json.dumps(data, indent=2, ensure_ascii=False)

    def to_markdown(self) -> str:
        body = self.text.replace(f"</{FENCE}>", f"<\\/{FENCE}>")
        head = f"# {self.title}\n\n" if self.title else ""
        listing = "\n".join(
            f"- [{i.get('title') or i.get('url')}]({i.get('url')})"
            + (f" — {i['snippet']}" if i.get("snippet") else "")
            for i in self.items
        )
        error = f"ERROR: {self.error}\n" if not self.ok else ""
        return f'<{FENCE} source="{self.source}" status="{self.status}">\n{error}{head}{body}{(chr(10) + listing) if listing else ""}\n</{FENCE}>\n'


def failure(source: str, url: str, error: str, status: int = 0) -> Envelope:
    return Envelope(ok=False, status=status, source=source, url=url, error=error)
