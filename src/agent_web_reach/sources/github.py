from __future__ import annotations

import os
import re
from urllib.parse import quote

from ..envelope import Envelope
from ..http import Fetcher
from .common import done, get_json

API = "https://api.github.com"


def headers() -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return h


def read(f: Fetcher, url: str) -> Envelope:
    m = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)(?:/(issues|pull)/(\d+))?", url)
    if not m:
        raise ValueError("not a GitHub repository, issue or pull request URL")
    owner, repo, kind, number = m.groups()
    repo = repo.removesuffix(".git")
    if kind:
        issue = get_json(f, f"{API}/repos/{owner}/{repo}/issues/{number}", headers())
        comments = get_json(f, f"{API}/repos/{owner}/{repo}/issues/{number}/comments?per_page=50", headers())
        body = [
            f"{issue['user']['login']} ({issue['created_at']}), state {issue['state']}:",
            "",
            issue.get("body") or "",
        ]
        for c in comments:
            body += ["", "---", f"{c['user']['login']} ({c['created_at']}):", c.get("body") or ""]
        return done("github", url, f"{owner}/{repo}#{number}: {issue['title']}", "\n".join(body))
    info = get_json(f, f"{API}/repos/{owner}/{repo}", headers())
    r = f.get(
        f"{API}/repos/{owner}/{repo}/readme", {**headers(), "Accept": "application/vnd.github.raw+json"}
    )
    readme = r.text() if r.status == 200 else "(no README)"
    head = f"{info.get('description') or ''}\n\nStars {info['stargazers_count']} · language {info.get('language')} · license {(info.get('license') or {}).get('spdx_id')} · last push {info['pushed_at']}\n\n"
    return done("github", url, info["full_name"], head + readme)


def search(f: Fetcher, q: str) -> Envelope:
    data = get_json(f, f"{API}/search/repositories?q={quote(q)}&per_page=10", headers())
    items = [
        {
            "title": r["full_name"],
            "url": r["html_url"],
            "snippet": f"{r.get('description') or ''} ({r['stargazers_count']} stars)",
        }
        for r in data["items"]
    ]
    return done(
        "github", f"{API}/search/repositories?q={quote(q)}", f"GitHub repositories for {q}", "", items
    )
