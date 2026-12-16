"""Guarded fetch: scheme and IP checks on every hop, size cap, identifying User-Agent, per-host interval,
Retry-After, robots.txt and an on-disk ETag cache."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__
from .guard import Blocked, Resolver, check, system_resolver

MAX_BYTES = 5 * 1024 * 1024


class RobotsBlocked(Blocked):
    """robots.txt disallows this URL for our User-Agent."""


class TooLarge(Exception):
    """The response is bigger than the size cap."""


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes
    url: str
    from_cache: bool = False

    def text(self) -> str:
        charset = "utf-8"
        ctype = self.headers.get("content-type", "")
        if "charset=" in ctype:
            charset = ctype.split("charset=")[1].split(";")[0].strip()
        return self.body.decode(charset, errors="replace")


def cache_dir() -> Path:
    return Path(
        os.environ.get("AWR_CACHE_DIR")
        or (Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "agent-web-reach")
    )


def user_agent() -> str:
    contact = os.environ.get("AWR_CONTACT")
    return f"agent-web-reach/{__version__} (+https://github.com/NHTanvir/agent-web-reach{'; ' + contact if contact else ''})"


class _Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, resolver: Resolver) -> None:
        self.resolver = resolver

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        check(newurl, self.resolver)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Fetcher:
    def __init__(
        self,
        resolver: Resolver = system_resolver,
        sleep: Callable[[float], None] = time.sleep,
        cache: bool = True,
    ) -> None:
        self.resolver = resolver
        self.sleep = sleep
        self.cache = cache
        self.last: dict[str, float] = {}
        self.robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _interval(self, host: str) -> None:
        gap = float(os.environ.get("AWR_MIN_INTERVAL", "1.0"))
        wait = self.last.get(host, 0) + gap - time.monotonic()
        if wait > 0:
            self.sleep(wait)
        self.last[host] = time.monotonic()

    def _key(self, url: str) -> Path:
        return cache_dir() / hashlib.sha256(url.encode()).hexdigest()

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            parser = urllib.robotparser.RobotFileParser()
            try:
                r = self.get(f"{origin}/robots.txt", robots=False, cache=False)
                if r.status in (401, 403):
                    parser.parse(["User-agent: *", "Disallow: /"])
                elif r.status >= 400:
                    parser.parse([])
                else:
                    parser.parse(r.text().splitlines())
                self.robots[origin] = parser
            except Blocked:
                raise
            except Exception:
                self.robots[origin] = None
        known = self.robots[origin]
        return known is None or known.can_fetch(user_agent(), url)

    def get(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        robots: bool = False,
        cache: bool | None = None,
        data: bytes | None = None,
        retries: int = 2,
        max_bytes: int = MAX_BYTES,
    ) -> Response:
        check(url, self.resolver)
        if robots and not self.allowed(url):
            raise RobotsBlocked(f"robots.txt disallows {url}")
        use_cache = (self.cache if cache is None else cache) and data is None
        host = urlsplit(url).hostname or ""
        req_headers = {"User-Agent": user_agent(), "Accept": "*/*", **(headers or {})}
        meta_file = self._key(url).with_suffix(".json")
        if use_cache and meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                if meta.get("etag"):
                    req_headers["If-None-Match"] = meta["etag"]
                if meta.get("last_modified"):
                    req_headers["If-Modified-Since"] = meta["last_modified"]
            except (OSError, ValueError):
                meta = {}
        opener = urllib.request.build_opener(_Redirects(self.resolver))
        for attempt in range(retries + 1):
            self._interval(host)
            request = urllib.request.Request(url, data=data, headers=req_headers)
            try:
                with opener.open(request, timeout=20) as resp:
                    body = resp.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise TooLarge(f"response is larger than {max_bytes // 1024 // 1024} MB")
                    hdrs = {k.lower(): v for k, v in resp.headers.items()}
                    result = Response(resp.status, hdrs, body, resp.url)
            except urllib.error.HTTPError as exc:
                hdrs = {k.lower(): v for k, v in exc.headers.items()}
                if exc.code == 304 and use_cache and meta_file.exists():
                    cached = self._key(url).with_suffix(".body")
                    stored = json.loads(meta_file.read_text(encoding="utf-8"))
                    return Response(200, stored.get("headers", {}), cached.read_bytes(), url, from_cache=True)
                if exc.code in (429, 503) and attempt < retries:
                    try:
                        delay = min(float(hdrs.get("retry-after", "1")), 30.0)
                    except ValueError:
                        delay = 1.0
                    self.sleep(delay)
                    continue
                return Response(exc.code, hdrs, exc.read(max_bytes), url)
            except urllib.error.URLError as exc:
                if isinstance(exc.reason, Blocked):
                    raise exc.reason from exc
                raise ConnectionError(str(exc.reason)) from exc
            if (
                use_cache
                and result.status == 200
                and (result.headers.get("etag") or result.headers.get("last-modified"))
            ):
                cache_dir().mkdir(parents=True, exist_ok=True)
                self._key(url).with_suffix(".body").write_bytes(result.body)
                meta_file.write_text(
                    json.dumps(
                        {
                            "etag": result.headers.get("etag"),
                            "last_modified": result.headers.get("last-modified"),
                            "headers": {"content-type": result.headers.get("content-type", "")},
                        }
                    ),
                    encoding="utf-8",
                )
            return result
        return Response(429, {}, b"", url)

    def json(self, url: str, headers: dict[str, str] | None = None) -> object:
        r = self.get(url, {"Accept": "application/json", **(headers or {})})
        if r.status >= 400:
            raise ConnectionError(f"HTTP {r.status}")
        return json.loads(r.body)
