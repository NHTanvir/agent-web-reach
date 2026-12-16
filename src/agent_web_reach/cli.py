"""agent-web-reach: read <url>, search <query>, sources, and <source> search <query>."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from . import router
from . import search as websearch
from .envelope import Envelope, failure
from .guard import Blocked
from .http import Fetcher, TooLarge
from .sources import arxiv, bluesky, github, hn, mastodon, rss, stackexchange, web, wikipedia, youtube

READERS: dict[str, Callable[[Fetcher, str], Envelope]] = {
    "github": github.read,
    "hn": hn.read,
    "stackexchange": stackexchange.read,
    "arxiv": arxiv.read,
    "wikipedia": wikipedia.read,
    "rss": rss.read,
    "bluesky": bluesky.read,
    "mastodon": mastodon.read,
    "youtube": youtube.read,
    "web": web.read,
}
SEARCHERS: dict[str, Callable[[Fetcher, str], Envelope]] = {
    "github": github.search,
    "hn": hn.search,
    "stackexchange": stackexchange.search,
    "so": stackexchange.search,
    "arxiv": arxiv.search,
    "wikipedia": wikipedia.search,
    "wiki": wikipedia.search,
    "web": websearch.web,
}


def read(fetcher: Fetcher, url: str) -> tuple[Envelope, int]:
    """Returns (envelope, exit code): 0 ok, 1 ok:false, 3 blocked by the guard or robots.txt."""
    source = router.route(url)
    try:
        return READERS[source](fetcher, url), 0
    except Blocked as exc:
        return failure(source, url, f"blocked: {exc}"), 3
    except TooLarge as exc:
        return failure(source, url, str(exc)), 1
    except (ConnectionError, ValueError, KeyError, TypeError, OSError) as exc:
        message = str(exc) or type(exc).__name__
        status = (
            int(message.split("HTTP ")[1].split()[0])
            if message.startswith("HTTP ") and message.split("HTTP ")[1][:3].isdigit()
            else 0
        )
        return failure(source, url, message, status), 1


def do_search(fetcher: Fetcher, source: str, q: str) -> tuple[Envelope, int]:
    try:
        env = SEARCHERS[source](fetcher, q)
        return env, 0 if env.ok else 1
    except Blocked as exc:
        return failure(source, "", f"blocked: {exc}"), 3
    except (ConnectionError, ValueError, KeyError, TypeError, OSError) as exc:
        return failure(source, "", str(exc) or type(exc).__name__), 1


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agent-web-reach", description=__doc__)
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.add_argument("--max-chars", type=int, default=20000)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read", help="read a URL through the right source")
    r.add_argument("url")
    s = sub.add_parser("search", help="search (web needs a configured backend)")
    s.add_argument("query")
    s.add_argument("--source", choices=sorted(SEARCHERS), default="web")
    sub.add_parser("sources", help="list sources and which environment variables they use")
    for name in ("github", "hn", "stackexchange", "arxiv", "wikipedia"):
        x = sub.add_parser(name, help=f"{name} search")
        xs = x.add_subparsers(dest="action", required=True)
        xs.add_parser("search").add_argument("query")
    return p


SOURCES = """github        read repo, README, issue or PR with comments; search repositories   (GITHUB_TOKEN optional)
hn            read an item tree; search stories (Algolia)
stackexchange read a question with answers by score; search                          (STACKEXCHANGE_KEY optional)
arxiv         read an abstract; search
wikipedia     read an article as text; search
rss           read an RSS or Atom feed
bluesky       read a public post thread
mastodon      read a status and its replies
youtube       oEmbed metadata only
web           any page: local HTML to Markdown, robots.txt honoured
search web    AWR_SEARXNG_URL, BRAVE_API_KEY or TAVILY_API_KEY"""


def emit(env: Envelope, fmt: str, max_chars: int) -> None:
    env.clip(max_chars)
    sys.stdout.write(env.to_json() + "\n" if fmt == "json" else env.to_markdown())


def main(argv: list[str] | None = None, fetcher: Fetcher | None = None) -> int:
    args = parser().parse_args(argv)
    f = fetcher or Fetcher()
    if args.cmd == "sources":
        print(SOURCES)
        return 0
    if args.max_chars < 100:
        print("error: --max-chars must be at least 100", file=sys.stderr)
        return 2
    if args.cmd == "read":
        env, code = read(f, args.url)
    elif args.cmd == "search":
        env, code = do_search(f, args.source, args.query)
    else:
        env, code = do_search(f, args.cmd, args.query)
    emit(env, args.format, args.max_chars)
    return code if code else (0 if env.ok else 1)
