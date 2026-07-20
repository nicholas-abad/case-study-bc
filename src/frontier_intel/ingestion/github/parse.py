"""[PURE] Shape GitHub API data into per-member signal records.

No HTTP here — the client fetches, this turns raw logins/names/contributor-lists
into the records the pipeline persists. Kept pure so the tallying logic (which is
where off-by-one bugs hide) is unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MemberRecord:
    login: str
    name: str | None  # display name if known (for entity resolution), else None
    lab_key: str
    n_repos_owned: int  # of the sampled org repos, how many this login contributed to


def tally_repo_ownership(contributor_lists: list[list[str]]) -> dict[str, int]:
    """login -> number of (sampled) repos they contributed to. Deduplicates
    within a repo so one login counts at most once per repo."""
    counts: dict[str, int] = {}
    for logins in contributor_lists:
        for login in set(logins):
            counts[login] = counts.get(login, 0) + 1
    return counts


def build_member_records(
    logins: list[str],
    names: dict[str, str | None],
    ownership: dict[str, int],
    lab_key: str,
) -> list[MemberRecord]:
    """One record per unique member login, in stable order."""
    out: list[MemberRecord] = []
    for login in dict.fromkeys(logins):  # dedupe, preserve order
        out.append(
            MemberRecord(
                login=login,
                name=names.get(login),
                lab_key=lab_key,
                n_repos_owned=ownership.get(login, 0),
            )
        )
    return out
