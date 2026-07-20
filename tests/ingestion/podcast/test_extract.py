"""podcast windows + transcript pass: window building [PURE], role promotion,
and the cite-or-drop quote gate (offline — stub caller, fake client)."""

from __future__ import annotations

from frontier_intel.ingestion.podcast.extract import run_extract
from frontier_intel.ingestion.podcast.pipeline import ingest
from frontier_intel.ingestion.podcast.schemas import MoveMention, PersonRole, PodcastExtraction
from frontier_intel.ingestion.podcast.windows import MAX_WINDOWS, build_windows
from frontier_intel.registry import accumulator
from frontier_intel.storage import connect

# --- windows [PURE] ----------------------------------------------------------


def test_windows_first_mention_and_move_verb():
    text = (
        "intro chatter " * 100
        + " today my guest is Dario Amodei who runs Anthropic "
        + "filler " * 400
        + " and you know Dario Amodei left Google back then "
        + "outro " * 100
    )
    wins = build_windows(text, ["dario amodei"])
    assert 1 <= len(wins) <= MAX_WINDOWS
    assert any("guest is dario amodei" in w for w in wins)  # first mention window
    assert any("left google" in w for w in wins)  # move-verb window


def test_windows_empty_when_name_absent():
    assert build_windows("nothing relevant here " * 200, ["dario amodei"]) == []


def test_windows_merge_overlaps_and_cap():
    # many adjacent mentions with verbs must merge and respect the cap
    text = (" Dario Amodei joined X " + "pad " * 30) * 40
    wins = build_windows(text, ["dario amodei"])
    assert len(wins) <= MAX_WINDOWS


# --- run_extract -------------------------------------------------------------

FEED = """<?xml version="1.0"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
  <item>
    <title>Dario Amodei on everything</title>
    <link>https://www.dwarkesh.com/p/dario</link>
    <guid>gd-1</guid>
    <enclosure url="https://cdn.example/d.mp3" type="audio/mpeg"/>
    <content:encoded>{body}</content:encoded>
  </item>
</channel></rss>""".format(
    body=("intro " * 50)
    + " welcome, my guest today is Dario Amodei of Anthropic "
    + ("talk " * 5000)
    + " when Dario Amodei left Google Brain it changed things "
    + ("more " * 3000)
)


class FakeClient:
    def __init__(self, feed):
        self.feed = feed

    def fetch_feed(self, url, probe=True):
        return self.feed

    def fetch_page(self, url, headers=None):
        return None

    def close(self):
        pass


class StubCaller:
    """Duck-types LLMCaller.call; records prompts, returns a canned extraction."""

    def __init__(self, result):
        self.result = result
        self.calls = []

    def call(self, **kwargs):
        self.calls.append(kwargs)
        return self.result, 1


def _seeded(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    accumulator.get_or_create_entity(
        conn, kind="person", name="Dario Amodei", origin="test", now="2026-01-01T00:00:00Z"
    )
    ingest(conn, client=FakeClient(FEED), sources=[{"show": "dwarkesh", "feed": "u"}])
    return conn


def test_extract_promotes_role_and_keeps_cited_move(tmp_path, monkeypatch):
    import frontier_intel.ingestion.podcast.extract as ex

    monkeypatch.setattr(ex, "RAW_DIR", tmp_path / "raw")
    ex._FEED_CACHE.clear()
    conn = _seeded(tmp_path)

    # the quote is a verbatim flattened-window substring; the bogus one is not
    good_quote = "dario amodei left google brain"
    result = PodcastExtraction(
        people=[PersonRole(name="dario amodei", role="guest")],
        moves=[
            MoveMention(person="dario amodei", to_org="Anthropic", quote=good_quote),
            MoveMention(person="dario amodei", to_org="Mars Corp", quote="not in any window"),
        ],
    )
    caller = StubCaller(result)
    report = run_extract(conn, caller, model="anthropic/claude-opus-4-8", client=FakeClient(FEED))

    assert report.episodes_processed == 1
    assert report.roles_promoted == 1
    row = conn.execute("SELECT role, match_source FROM episode_people").fetchone()
    assert row["role"] == "guest" and row["match_source"] == "transcript"
    # cite-or-drop: only the verbatim-quoted move survives
    assert len(report.moves) == 1 and report.moves[0]["to_org"] == "Anthropic"
    # and it was staged as an unverified move_lead (not a fact)
    from frontier_intel.registry.leads import load_leads

    leads = load_leads(conn)
    assert len(leads) == 1
    assert leads[0]["source"] == "podcast" and leads[0]["status"] == "unverified"
    assert leads[0]["to_org"] == "Anthropic"
    # transcript stored with provenance
    n = conn.execute(
        "SELECT COUNT(*) c FROM raw_items WHERE source='podcast_transcript'"
    ).fetchone()["c"]
    assert n == 1
    # the prompt carried windows, not the whole transcript
    sent = caller.calls[0]["user_text"]
    assert len(sent) < 10_000


def test_extract_never_writes_unmatched_names(tmp_path, monkeypatch):
    import frontier_intel.ingestion.podcast.extract as ex

    monkeypatch.setattr(ex, "RAW_DIR", tmp_path / "raw")
    ex._FEED_CACHE.clear()
    conn = _seeded(tmp_path)
    result = PodcastExtraction(people=[PersonRole(name="somebody else", role="guest")], moves=[])
    run_extract(
        conn, StubCaller(result), model="anthropic/claude-opus-4-8", client=FakeClient(FEED)
    )
    row = conn.execute("SELECT role FROM episode_people").fetchone()
    assert row["role"] == "mentioned"  # untouched — model can't invent people


def test_quote_gate_tolerates_recasing_but_not_fabrication(tmp_path, monkeypatch):
    import frontier_intel.ingestion.podcast.extract as ex

    monkeypatch.setattr(ex, "RAW_DIR", tmp_path / "raw")
    conn = _seeded(tmp_path)
    result = PodcastExtraction(
        people=[],
        moves=[
            # model re-cased the quote — content IS from a window: must survive
            MoveMention(
                person="dario amodei",
                to_org="Anthropic",
                quote="When Dario Amodei LEFT Google Brain",
            ),
            MoveMention(person="dario amodei", to_org="Nowhere Inc", quote="fabricated words"),
        ],
    )
    report = run_extract(
        conn, StubCaller(result), model="anthropic/claude-opus-4-8", client=FakeClient(FEED)
    )
    assert [m["to_org"] for m in report.moves] == ["Anthropic"]


def test_one_bad_episode_does_not_sink_the_pass(tmp_path, monkeypatch):
    import frontier_intel.ingestion.podcast.extract as ex

    monkeypatch.setattr(ex, "RAW_DIR", tmp_path / "raw")
    conn = _seeded(tmp_path)

    class ExplodingFetch(FakeClient):
        def fetch_feed(self, url, probe=True):
            raise RuntimeError("boom")

    report = run_extract(
        conn,
        StubCaller(PodcastExtraction()),
        model="anthropic/claude-opus-4-8",
        client=ExplodingFetch(FEED),
    )
    # the (only) episode failed on fetch but the run completed with a report
    assert report.episodes_processed == 0 and report.skipped_no_transcript == 1


def test_dense_speaker_labelled_transcript_stays_bounded():
    # review (opus): a transcript where the guest's full name prefixes EVERY turn
    # (Cognitive Revolution's exact format) previously merge-coalesced into one
    # ~23k-char window — the full transcript by the back door. All three bounds
    # must hold no matter how dense the hits are.
    from frontier_intel.ingestion.podcast.windows import (
        MAX_SPAN_CHARS,
        MAX_TOTAL_CHARS,
        MAX_WINDOWS,
    )

    turn = " Dario Amodei: and then we left that approach behind, you know, "
    text = (turn + "padding words here " * 10) * 200  # ~40k chars, hits everywhere
    wins = build_windows(text, ["dario amodei"])
    assert wins, "dense transcript must still produce windows"
    assert len(wins) <= MAX_WINDOWS
    assert all(len(w) <= MAX_SPAN_CHARS for w in wins)
    assert sum(len(w) for w in wins) <= MAX_TOTAL_CHARS


def test_move_windows_survive_truncation_over_plain_mentions():
    # many early plain mentions + ONE late move statement: the move window must
    # not be dropped by the count cap (moves are the higher-value signal)
    blocks = []
    for i in range(8):  # 8 well-separated plain-mention windows
        blocks.append(f" section {i} " + "filler " * 300 + " Dario Amodei spoke about safety ")
    blocks.append("filler " * 300 + " later on Dario Amodei joined a new lab called Zeta ")
    text = "".join(blocks)
    wins = build_windows(text, ["dario amodei"])
    assert any("joined a new lab" in w for w in wins)


def test_transcript_role_cannot_be_demoted_on_rerun(tmp_path, monkeypatch):
    import frontier_intel.ingestion.podcast.extract as ex

    monkeypatch.setattr(ex, "RAW_DIR", tmp_path / "raw")
    conn = _seeded(tmp_path)
    guest = PodcastExtraction(people=[PersonRole(name="dario amodei", role="guest")], moves=[])
    run_extract(conn, StubCaller(guest), model="anthropic/claude-opus-4-8", client=FakeClient(FEED))
    # a flaky re-run answering 'mentioned' must NOT demote the confirmed guest
    mentioned = PodcastExtraction(
        people=[PersonRole(name="dario amodei", role="mentioned")], moves=[]
    )
    run_extract(
        conn, StubCaller(mentioned), model="anthropic/claude-opus-4-8", client=FakeClient(FEED)
    )
    row = conn.execute("SELECT role FROM episode_people").fetchone()
    assert row["role"] == "guest"
