"""[HTTP] GitHub org-membership client — reaches the engineers who ship but
don't publish (the population OpenAlex/paper discovery misses).

Public org membership = a confirmed lab affiliation. With a GITHUB_TOKEN (the
5000/hr pool) we additionally fetch display names (for cross-source entity
resolution) and a bounded repo-ownership tally; unauthenticated (60/hr) we take
logins only and skip the extras rather than burn the tiny quota.

Honest coverage caveat: many orgs hide their members (Anthropic exposed 0 public
members when probed), so this source lifts Meta/Mistral/Qwen/DeepSeek far more
than the labs that keep membership private.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

API = "https://api.github.com"
USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"


@dataclass(frozen=True)
class OrgMember:
    login: str
    name: str | None


class GitHubClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        token: str | None = None,
        min_interval: float = 0.2,
    ) -> None:
        self.token = token if token is not None else os.environ.get("GITHUB_TOKEN")
        self.authenticated = bool(self.token)
        headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        self.min_interval = min_interval
        self._last = 0.0
        self._http = http or httpx.Client(headers=headers, follow_redirects=True, timeout=30)

    def close(self) -> None:
        self._http.close()

    def _get(self, path: str, params: dict | None = None) -> object | None:
        """GET a path; None on 404 (missing org/user). Retries transient errors."""
        url = f"{API}{path}"
        for attempt in range(4):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self._http.get(url, params=params)
                if r.status_code == 404:
                    return None
                # rate limits: honor Retry-After (secondary limits) when present;
                # primary limits reset hourly (X-RateLimit-Reset) which we won't
                # wait for, so the delay is capped and exhaustion truncates + logs.
                if r.status_code in (403, 429):
                    retry_after = r.headers.get("Retry-After", "")
                    delay = min(int(retry_after), 60) if retry_after.isdigit() else 2 + 3 * attempt
                    time.sleep(delay)
                    continue
                r.raise_for_status()
                return r.json()
            except httpx.HTTPError:
                if attempt == 3:
                    raise
                time.sleep(1 + attempt)
        logger.warning("github: gave up on %s (rate limit/errors) — results may be truncated", path)
        return None

    def _paginate(self, path: str, params: dict | None = None, max_pages: int = 20) -> list:
        """Follow ?page pagination (100/page) up to max_pages; flat list."""
        out: list = []
        params = dict(params or {})
        params["per_page"] = 100
        page = 1
        while page <= max_pages:
            params["page"] = page
            batch = self._get(path, params)
            if not batch:  # None (404) or empty page
                break
            out.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return out

    def org_member_logins(self, org: str) -> list[str]:
        """Public members of the org (login only)."""
        members = self._paginate(f"/orgs/{org}/public_members")
        return [m["login"] for m in members if m.get("login")]

    def user_name(self, login: str) -> str | None:
        """Display name for a user (for entity resolution), or None."""
        return self.user_profile(login)[0]

    def user_profile(self, login: str) -> tuple[str | None, str | None, str | None]:
        """(display_name, twitter_username, blog_url) from ONE /users call. Both the
        twitter handle and the personal-site URL are SELF-asserted on the person's
        own GitHub profile — free, namesake-safe inputs for the visibility axis
        (the blog URL feeds the personal-site handle resolver)."""
        u = self._get(f"/users/{login}")
        if not isinstance(u, dict):
            return None, None, None
        tw = u.get("twitter_username")
        handle = tw.strip().lstrip("@").lower() if isinstance(tw, str) and tw.strip() else None
        blog = u.get("blog")
        site = blog.strip() if isinstance(blog, str) and blog.strip() else None
        return u.get("name"), handle, site

    def org_repo_names(self, org: str, limit: int) -> list[str]:
        """Up to `limit` org repos, most-recently-pushed first."""
        repos = self._paginate(
            f"/orgs/{org}/repos", {"sort": "pushed", "type": "public"}, max_pages=2
        )
        return [r["name"] for r in repos[:limit] if r.get("name")]

    def repo_contributor_logins(self, org: str, repo: str) -> list[str]:
        """Contributor logins for one repo (top page)."""
        rows = self._get(f"/repos/{org}/{repo}/contributors", {"per_page": 100})
        if not isinstance(rows, list):
            return []
        return [c["login"] for c in rows if isinstance(c, dict) and c.get("login")]
