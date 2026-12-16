# agent-web-reach: let AI agents read and search the web through official APIs

```
uvx agent-web-reach read https://github.com/owner/repo/issues/12
uvx agent-web-reach search "pgbouncer transaction mode" --source so
uvx agent-web-reach read https://example.com/post --format json --max-chars 8000
```

Official and public APIs only: GitHub, Hacker News, Stack Exchange, arXiv, Wikipedia, RSS/Atom, Bluesky, Mastodon, YouTube oEmbed metadata, and any page. No browser, no cookies, no stealth, no CAPTCHA solving, no scraping of search-engine pages.

- **Honest results.** Every result is an envelope `{ok, status, source, url, title, text, items, fetched_at, truncated, error}`. 4xx/5xx, robots disallow, non-text content and JavaScript-only pages give `ok:false` with a reason.
- **Safe for agents.** Only `http(s)`; private, loopback, link-local and metadata addresses are refused, including after a redirect; 5 MB cap. HTML is converted locally; `<script>`, `<style>`, hidden elements and zero-width characters are dropped. Markdown output is wrapped in `<untrusted-web-content ...>` so an agent treats it as data.
- **Polite.** robots.txt for page reads, an identifying User-Agent (`AWR_CONTACT` is appended), a per-host interval (`AWR_MIN_INTERVAL`, default 1 s), `Retry-After` on 429/503, and an on-disk ETag / Last-Modified cache.
- **Search backends you configure:** `AWR_SEARXNG_URL`, `BRAVE_API_KEY` or `TAVILY_API_KEY`. Tokens come only from env vars: `GITHUB_TOKEN`, `STACKEXCHANGE_KEY`.

Exit codes: 0 ok, 1 `ok:false`, 2 usage, 3 blocked by the guard or robots.txt. A Claude/Codex/Gemini skill is in `skills/agent-web-reach/SKILL.md`.

## Limits

- No JavaScript rendering, no login-walled pages, no video download or transcripts, no MCP server in v0.1.
- Adapters follow the public API shapes; they were not run against the live services here.

MIT licensed.
