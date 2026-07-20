"""GitHub org-membership pipeline: public members -> register + signals.

Current-state snapshot (not a day stream): membership is "who's in the org now,"
so `day` is ignored and re-running is idempotent (entities/identities upsert;
contributor_signals GitHub columns are recomputed). One pull covers every lab in
LAB_GITHUB_ORGS. Each member becomes a person entity (display name if known, else
login) with a confirmed `github` identity — the layer-below engineers who never
appear on a paper.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, date, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.github.client import GitHubClient
from frontier_intel.ingestion.github.parse import build_member_records, tally_repo_ownership
from frontier_intel.registry import accumulator, discover

logger = logging.getLogger(__name__)

SOURCE = "github"

# lab key -> GitHub org login. Some labs keep members private (Anthropic: 0
# public), so coverage is honestly uneven — reported per-org at run time.
LAB_GITHUB_ORGS: dict[str, str] = {
    "openai": "openai",
    "anthropic": "anthropics",
    "google_deepmind": "google-deepmind",
    "meta_fair": "facebookresearch",
    "mistral": "mistralai",
    "deepseek": "deepseek-ai",
    "qwen": "QwenLM",
    "xai": "xai-org",
}

REPO_SAMPLE = 20  # ownership tally is bounded to this many recent repos per org
NAME_LOOKUP_CAP = 300  # display-name fetch is 1 call/member — bound the fan-out


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ingest_day(
    conn: sqlite3.Connection,
    day: date,  # noqa: ARG001 — membership is current-state; day is ignored by design
    *,
    client: GitHubClient | None = None,
) -> IngestResult:
    """Pull public members for every configured lab org. Idempotent."""
    client = client or GitHubClient()
    now = _utcnow()
    seen = new = errors = 0
    if not client.authenticated:
        logger.warning(
            "github: no GITHUB_TOKEN — logins only (no display names / ownership), "
            "and the 60/hr unauth limit may truncate large orgs"
        )

    for lab_key, org in LAB_GITHUB_ORGS.items():
        try:
            logins = client.org_member_logins(org)
        except Exception:  # one bad org must not sink the rest
            logger.exception("github: failed to fetch members for %s", org)
            errors += 1
            continue

        # ownership tally + display names only when authenticated (quota-aware)
        ownership: dict[str, int] = {}
        names: dict[str, str | None] = {}
        twitters: dict[str, str] = {}  # login -> self-asserted X handle (free, from same call)
        sites: dict[str, str] = {}  # login -> personal-site URL (feeds the site handle resolver)
        if client.authenticated and logins:
            repos = client.org_repo_names(org, REPO_SAMPLE)
            ownership = tally_repo_ownership(
                [client.repo_contributor_logins(org, r) for r in repos]
            )
            # display names cost one /users call each: bound the fan-out and say so
            named = logins[:NAME_LOOKUP_CAP]
            if len(logins) > NAME_LOOKUP_CAP:
                logger.info(
                    "github: %s has %d members; fetching names for the first %d "
                    "(the rest are keyed by login)",
                    org,
                    len(logins),
                    NAME_LOOKUP_CAP,
                )
            for login in named:  # one /users call yields name + twitter + personal site
                nm, tw, site = client.user_profile(login)
                names[login] = nm
                if tw:
                    twitters[login] = tw
                if site:
                    sites[login] = site

        records = build_member_records(logins, names, ownership, lab_key)
        logger.info("github: %s (%s) — %d public members", lab_key, org, len(records))
        for rec in records:
            # Without a display name we key by LOGIN, which won't match a
            # name-keyed discovery entity ("colah" != "chris olah") — so
            # login-only members land as separate entities (the documented ER
            # limitation; cross-source ID linkage via the github identity is the
            # next step).
            display = rec.name or rec.login
            eid = accumulator.get_or_create_entity(
                conn, kind="person", name=display, origin="github", now=now
            )
            before = conn.total_changes
            accumulator.add_identity(
                conn,
                eid,
                namespace="github",
                value=rec.login,
                tier="confirmed",
                evidence_url=f"https://github.com/{rec.login}",
                now=now,
            )
            conn.execute(
                """INSERT OR IGNORE INTO entity_promotions
                   (entity_id, reason, paper_id, burst_id, detail, observed_at)
                   VALUES (?, 'github_org_member', NULL, NULL, ?, ?)""",
                (eid, f"public member of {org} ({lab_key})", now),
            )
            # self-asserted X handle from their GitHub profile — a free, namesake-safe
            # feed for the visibility axis (never the contribution score)
            if twitters.get(rec.login):
                accumulator.add_identity(
                    conn,
                    eid,
                    namespace="x",
                    value=twitters[rec.login].lstrip("@").casefold(),  # fold at storage
                    tier="strong",
                    evidence_url=f"https://github.com/{rec.login}",
                    now=now,
                )
            if sites.get(rec.login):  # personal-site URL -> input for the site handle resolver
                accumulator.add_identity(
                    conn,
                    eid,
                    namespace="website",
                    value=sites[rec.login],
                    tier="strong",
                    evidence_url=f"https://github.com/{rec.login}",
                    now=now,
                )
            discover.upsert_github_signal(
                conn,
                eid,
                github_login=rec.login,
                n_repos_owned=rec.n_repos_owned,
                lab_key=lab_key,
                now=now,
            )
            seen += 1
            if conn.total_changes > before:
                new += 1
    conn.commit()
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
