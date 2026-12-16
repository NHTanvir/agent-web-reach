"""HTML to Markdown with the standard library: main content only, nothing hidden, no zero-width tricks."""

from __future__ import annotations

import re
from html.parser import HTMLParser

SKIP = {
    "script",
    "style",
    "noscript",
    "template",
    "iframe",
    "svg",
    "canvas",
    "object",
    "embed",
    "head",
    "select",
    "option",
}
CHROME = {"nav", "header", "footer", "aside", "form", "dialog"}
VOID = {"br", "hr", "img", "input", "meta", "link", "source", "area", "base", "col", "wbr", "track", "param"}
ZERO_WIDTH = re.compile("[​-‏‪-‮⁠-⁤﻿­]")
HIDDEN_STYLE = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|opacity\s*:\s*0(?![.\d])|height\s*:\s*0(?:px)?\s*;?\s*overflow\s*:\s*hidden",
    re.I,
)


def clean_text(text: str) -> str:
    return ZERO_WIDTH.sub("", text)


class _Parser(HTMLParser):
    def __init__(self, only_main: bool) -> None:
        super().__init__(convert_charrefs=True)
        self.only_main = only_main
        self.title = ""
        self.out: list[str] = []
        self.stack: list[tuple[str, bool]] = []  # (tag, suppresses output)
        self.in_title = False
        self.main_depth = 0
        self.pre = 0
        self.href: list[str | None] = []
        self.list_stack: list[int] = []

    @property
    def suppressed(self) -> bool:
        return any(s for _, s in self.stack) or (self.only_main and self.main_depth == 0)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "title":
            self.in_title = True
        if tag in VOID:
            if tag == "br" and not self.suppressed:
                self.out.append("\n")
            elif tag == "hr" and not self.suppressed:
                self.out.append("\n\n---\n\n")
            return
        hidden = (
            "hidden" in a or a.get("aria-hidden") == "true" or bool(HIDDEN_STYLE.search(a.get("style", "")))
        )
        self.stack.append((tag, tag in SKIP or hidden or (tag in CHROME and not self.only_main)))
        if tag in {"main", "article"}:
            self.main_depth += 1
        if self.suppressed:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in {"p", "div", "section", "tr", "blockquote"}:
            self.out.append("\n\n" + ("> " if tag == "blockquote" else ""))
        elif tag in {"ul", "ol"}:
            self.list_stack.append(0 if tag == "ul" else 1)
            self.out.append("\n")
        elif tag == "li":
            n = self.list_stack[-1] if self.list_stack else 0
            self.out.append("\n" + ("  " * max(len(self.list_stack) - 1, 0)) + (f"{n}. " if n else "- "))
            if self.list_stack and n:
                self.list_stack[-1] += 1
        elif tag == "pre":
            self.pre += 1
            self.out.append("\n\n```\n")
        elif tag == "code" and not self.pre:
            self.out.append("`")
        elif tag in {"strong", "b"}:
            self.out.append("**")
        elif tag in {"em", "i"}:
            self.out.append("*")
        elif tag == "a":
            self.href.append(a.get("href") or None)
            self.out.append("[")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag in VOID or not any(t == tag for t, _ in self.stack):
            return
        while self.stack:
            top, hid = self.stack.pop()
            if top in {"main", "article"}:
                self.main_depth -= 1
            if top == tag:
                break
        if self.suppressed:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "section", "tr", "blockquote"}:
            self.out.append("\n")
        elif tag in {"ul", "ol"}:
            if self.list_stack:
                self.list_stack.pop()
            self.out.append("\n")
        elif tag == "pre":
            self.pre -= 1
            self.out.append("\n```\n")
        elif tag == "code" and not self.pre:
            self.out.append("`")
        elif tag in {"strong", "b"}:
            self.out.append("**")
        elif tag in {"em", "i"}:
            self.out.append("*")
        elif tag == "a":
            href = self.href.pop() if self.href else None
            self.out.append(f"]({href})" if href and not href.startswith(("javascript:", "#")) else "]")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        if self.suppressed:
            return
        self.out.append(data if self.pre else re.sub(r"\s+", " ", data))


def to_markdown(html: str) -> tuple[str | None, str]:
    """Return (title, markdown). If the page has <main> or <article>, only that part is kept."""
    html = clean_text(html)
    only_main = bool(re.search(r"<(main|article)\b", html, re.I))
    parser = _Parser(only_main)
    parser.feed(html)
    parser.close()
    text = "".join(parser.out)
    text = re.sub(r"\[\]\([^)]*\)", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    title = re.sub(r"\s+", " ", parser.title).strip() or None
    return title, text
