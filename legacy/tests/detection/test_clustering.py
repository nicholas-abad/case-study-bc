"""Co-citation clustering on synthetic graphs with known answers."""

from frontier_intel.detection.clustering import co_citation_clusters


def citers(mapping):
    return {k: set(v) for k, v in mapping.items()}


def test_two_movements_separate():
    bursting = {"A", "B", "X", "Y"}
    # A,B co-cited by 3 papers; X,Y by 3 others; no cross edges
    citing = citers(
        {
            "c1": ["A", "B"],
            "c2": ["A", "B"],
            "c3": ["A", "B"],
            "c4": ["X", "Y"],
            "c5": ["X", "Y"],
            "c6": ["X", "Y", "other"],
        }
    )
    clusters = co_citation_clusters(bursting, citing, min_weight=3, max_bursting_cited=4)
    member_sets = sorted(tuple(c.members) for c in clusters)
    assert member_sets == [("A", "B"), ("X", "Y")]


def test_weak_edges_below_threshold_do_not_join():
    bursting = {"A", "B"}
    citing = citers({"c1": ["A", "B"], "c2": ["A", "B"]})  # weight 2 < 3
    clusters = co_citation_clusters(bursting, citing, min_weight=3)
    assert sorted(len(c.members) for c in clusters) == [1, 1]


def test_singletons_kept_and_labeled_by_title():
    bursting = {"A"}
    clusters = co_citation_clusters(bursting, {}, titles={"A": "Selective State Spaces"})
    assert clusters[0].label.startswith("Selective State Spaces")


def test_shared_token_label():
    bursting = {"A", "B", "C"}
    citing = citers({f"c{i}": ["A", "B", "C"] for i in range(4)})
    titles = {
        "A": "Mamba: Selective State Space Models",
        "B": "S4: Structured State Space Sequences",
        "C": "State Space Models are Strong Learners",
    }
    clusters = co_citation_clusters(bursting, citing, titles, min_weight=3, max_bursting_cited=4)
    assert len(clusters) == 1
    assert "state" in clusters[0].label and "3 papers" in clusters[0].label


def test_non_bursting_papers_never_enter():
    bursting = {"A"}
    citing = citers({"c1": ["A", "Z"], "c2": ["A", "Z"], "c3": ["A", "Z"]})
    clusters = co_citation_clusters(bursting, citing, min_weight=3)
    assert clusters[0].members == ("A",)  # Z co-cited heavily but not bursting


def test_hub_citers_do_not_chain_movements():
    """A survey citing many bursting papers must not merge them (observed
    live: mega-component of 51/53 without this)."""
    bursting = {"A", "B", "X", "Y"}
    citing = citers(
        {
            "c1": ["A", "B"],
            "c2": ["A", "B"],
            "c3": ["A", "B"],
            "c4": ["X", "Y"],
            "c5": ["X", "Y"],
            "c6": ["X", "Y"],
            # three surveys citing all four
            "s1": ["A", "B", "X", "Y"],
            "s2": ["A", "B", "X", "Y"],
            "s3": ["A", "B", "X", "Y"],
        }
    )
    clusters = co_citation_clusters(bursting, citing, min_weight=3, max_bursting_cited=3)
    member_sets = sorted(tuple(c.members) for c in clusters)
    assert member_sets == [("A", "B"), ("X", "Y")]
