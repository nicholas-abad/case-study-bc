"""HF daily-papers parsing: field mapping, skip-and-count, dedup, drift canary."""

import json
from datetime import date

from frontier_intel.ingestion.huggingface.parse import drift_hash, entry_count, parse_day

DAY = date(2023, 12, 5)


def item(pid="2312.00752", upvotes=10, comments=3, day="2023-12-05", **overrides):
    it = {
        "paper": {
            "id": pid,
            "upvotes": upvotes,
            "submittedOnDailyAt": f"{day}T00:00:00.000Z",
            "ai_summary": "volatile unread field",
            "githubStars": 42,
        },
        "numComments": comments,
        # TRAP field: varies per item, is NOT the featured date, must be ignored
        "publishedAt": "2023-12-01T10:00:00.000Z",
    }
    it.update(overrides)
    return it


def page(*items):
    return json.dumps(list(items)).encode()


def test_normal_day_two_papers():
    signals, skipped = parse_day([page(item(), item(pid="2311.99999", upvotes=7, comments=1))], DAY)
    assert skipped == 0
    assert [s.arxiv_id for s in signals] == ["2312.00752", "2311.99999"]
    first = signals[0]
    assert first.source == "hf_papers"
    assert first.external_id == "2023-12-05"
    assert first.kind == "feature"
    assert first.value == 10
    assert first.comments == 3
    assert first.event_at == "2023-12-05T00:00:00Z"  # midnight UTC of the featured day
    assert first.url == "https://huggingface.co/papers/2312.00752"


def test_versioned_id_normalized():
    signals, skipped = parse_day([page(item(pid="2312.00752v2"))], DAY)
    assert skipped == 0
    assert signals[0].arxiv_id == "2312.00752"
    assert signals[0].url == "https://huggingface.co/papers/2312.00752"


def test_empty_pages():
    assert parse_day([], DAY) == ([], 0)
    assert parse_day([b"[]"], DAY) == ([], 0)


def test_malformed_entries_skip_and_count():
    pages = [
        page(
            {"numComments": 3},  # missing paper
            {"paper": {"upvotes": 5}, "numComments": 1},  # missing paper.id
            item(upvotes="12"),  # non-int upvotes
            item(pid="2311.11111", comments=None),  # non-int comments
            item(pid="2310.00001"),  # the one good entry
        )
    ]
    signals, skipped = parse_day(pages, DAY)
    assert skipped == 4
    assert [s.arxiv_id for s in signals] == ["2310.00001"]


def test_non_arxiv_slug_skipped():
    signals, skipped = parse_day([page(item(pid="meta-llama/Llama-3-70B"), item())], DAY)
    assert skipped == 1
    assert [s.arxiv_id for s in signals] == ["2312.00752"]


def test_duplicate_paper_last_wins():
    signals, skipped = parse_day([page(item(upvotes=10), item(upvotes=25, comments=9))], DAY)
    assert skipped == 0
    assert len(signals) == 1
    assert signals[0].value == 25
    assert signals[0].comments == 9


def test_submitted_on_daily_mismatch_warns(caplog):
    with caplog.at_level("WARNING"):
        signals, skipped = parse_day([page(item(day="2023-12-04"))], DAY)
    assert any("submittedOnDailyAt" in r.message for r in caplog.records)
    # canary only: the entry is still parsed, not skipped
    assert skipped == 0 and len(signals) == 1


def test_entry_count_is_pre_skip_pre_dedup():
    pages = [page(item(), item(), {"numComments": 1}), page(item(pid="2311.12345"))]
    assert entry_count(pages) == 4


def test_drift_hash_ignores_volatile_unread_fields():
    a = page(item())
    b = json.dumps(
        [item(**{"paper": {**item()["paper"], "ai_summary": "REGENERATED", "githubStars": 999}})]
    ).encode()
    assert a != b
    assert drift_hash(a) == drift_hash(b)
    assert drift_hash(a) != drift_hash(page(item(upvotes=11)))
