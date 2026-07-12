"""[PURE] Co-citation clustering: bursting papers -> movements.

Papers cited TOGETHER by the same new papers belong to the same movement
(classical bibliometrics). Clustering is PRESENTATION, never measurement
(architecture A1 patch): it runs only over the currently-bursting set at
report time and touches no detection statistics.

v1 mechanics, deliberately simple: build the co-citation graph among
bursting papers (edge weight = number of distinct citing papers citing both
ends), threshold weak edges, take connected components. Labels are
mechanical (most-cited member's id + shared title tokens); LLM naming is
the extraction branch's job.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

MIN_CO_CITATIONS = 3  # co-cited by >=3 distinct papers -> same movement
# Hub filter: a citing paper citing MANY bursting papers is a survey/review,
# not evidence that its citees form one movement — without this, C(n,2)
# edges from a handful of surveys chain everything into one mega-component
# (observed on first real run: 51/53 papers in one blob).
MAX_BURSTING_CITED = 2
#
# KNOWN LIMITATION (measured on real data): even at hub<=2 / weight>=12, the
# hot-LLM core stays one dense component (~27 papers) — those papers ARE all
# heavily pairwise co-cited, so graph structure alone cannot separate
# "reasoning" from "efficiency" movements at this density. Components
# correctly split non-LLM outliers. Finer movement structure is SEMANTIC and
# belongs to the extraction branch (LLM naming/splitting), as designed.
STOPWORDS = frozenset(
    "a an the of for with via and or to in on by is are language large model models "
    "learning deep neural training data using towards efficient".split()
)


@dataclass(frozen=True)
class Cluster:
    key: str  # stable within a run: lexicographically-smallest member id
    members: tuple[str, ...]
    label: str  # mechanical v1 label


def co_citation_clusters(
    bursting: set[str],
    citing_to_cited: dict[str, set[str]],
    titles: dict[str, str] | None = None,
    *,
    min_weight: int = MIN_CO_CITATIONS,
    max_bursting_cited: int = MAX_BURSTING_CITED,
) -> list[Cluster]:
    """Group bursting papers into movements via shared citers.

    citing_to_cited: citing paper id -> set of cited ids (any universe; only
    pairs within `bursting` form edges).
    """
    weights: Counter[tuple[str, str]] = Counter()
    for cited_set in citing_to_cited.values():
        hot = sorted(bursting & cited_set)
        if len(hot) > max_bursting_cited:
            continue  # survey/review hub — not movement evidence
        for i, a in enumerate(hot):
            for b in hot[i + 1 :]:
                weights[(a, b)] += 1

    adj: dict[str, set[str]] = defaultdict(set)
    for (a, b), w in weights.items():
        if w >= min_weight:
            adj[a].add(b)
            adj[b].add(a)

    seen: set[str] = set()
    clusters: list[Cluster] = []
    for start in sorted(bursting):
        if start in seen:
            continue
        component = {start}
        frontier = [start]
        while frontier:
            node = frontier.pop()
            for nb in adj.get(node, ()):
                if nb not in component:
                    component.add(nb)
                    frontier.append(nb)
        seen |= component
        members = tuple(sorted(component))
        clusters.append(
            Cluster(key=members[0], members=members, label=_label(members, titles or {}))
        )
    return clusters


def _label(members: tuple[str, ...], titles: dict[str, str]) -> str:
    """Mechanical label: tokens shared across member titles, else the key."""
    if len(members) == 1:
        return titles.get(members[0], members[0])[:80]
    token_sets = []
    for m in members:
        title = titles.get(m, "")
        tokens = {t for t in re.findall(r"[a-z][a-z-]{2,}", title.lower()) if t not in STOPWORDS}
        if tokens:
            token_sets.append(tokens)
    shared = set.intersection(*token_sets) if len(token_sets) >= 2 else set()
    if shared:
        return " ".join(sorted(shared)[:4]) + f" ({len(members)} papers)"
    return f"movement:{members[0]} ({len(members)} papers)"
