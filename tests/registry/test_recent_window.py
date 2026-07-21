"""Phase 0 recent-window: window boundary, RFC-822 parsing, velocity ordering,
rollup name-matching (match-don't-mint), movers wrapper, markdown render."""

from __future__ import annotations

import pytest

from frontier_intel.registry import recent_window as rw
from frontier_intel.registry.scoring import Scored
from frontier_intel.storage import connect

AS_OF = "2026-07-21"  # cutoff = 2026-04-22 (90 days, inclusive)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "recent.sqlite")
    # register: two people, one lab
    c.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen)"
        " VALUES (1,'person','alice lead','seed','t'), (2,'person','bob quiet','seed','t')"
    )
    c.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, updated_at)"
        " VALUES (1,'openai','t'), (2,'meta_fair','t')"
    )
    # papers: one in-window WITH attention + tracked author, one in-window quiet,
    # one on the cutoff boundary (inclusive), one just outside
    for aid, title, pub in (
        ("2506.00001", "Hot recent paper", "2026-06-15T00:00:00Z"),
        ("2505.00002", "Quiet recent paper", "2026-05-01T00:00:00Z"),
        ("2504.00003", "Boundary paper", "2026-04-22T00:00:00Z"),
        ("2504.00004", "Too old paper", "2026-04-21T00:00:00Z"),
    ):
        c.execute(
            "INSERT INTO papers (arxiv_id, title, primary_category, categories,"
            " published_at, retrieved_at) VALUES (?,?,?,?,?,?)",
            (aid, title, "cs.LG", "cs.LG", pub, "t"),
        )
    c.execute(
        "INSERT INTO paper_authors (arxiv_id, position, name) VALUES"
        " ('2506.00001', 0, 'Alice Lead'),"  # matches via normalize_person
        " ('2506.00001', 1, 'Stranger Danger'),"  # must NOT match anyone
        " ('2505.00002', 0, 'Nobody Known')"
    )
    # attention: HN story + 2 HF featurings on the hot paper
    c.execute(
        "INSERT INTO signals (source, external_id, arxiv_id, kind, value, comments,"
        " event_at, observed_at, last_observed_at, tier) VALUES"
        " ('hn','h1','2506.00001','story',100,50,'2026-06-16T00:00:00Z','t','t','cheap'),"
        " ('hf_papers','f1','2506.00001','feature',NULL,NULL,"
        "  '2026-06-16T00:00:00Z','t','t','cheap'),"
        " ('hf_papers','f2','2506.00001','feature',NULL,NULL,"
        "  '2026-06-17T00:00:00Z','t','t','cheap')"
    )
    # x posts: person post (entity 1) at 3x the handle median, org post, old post
    c.execute(
        "INSERT INTO x_posts (post_id, handle, lab_key, text, created_at, likes,"
        " entity_id, retrieved_at) VALUES"
        " ('p1','alice','openai','big result!','2026-06-20T00:00:00Z',300,1,'t'),"
        " ('p2','alice','openai','meh','2026-06-01T00:00:00Z',100,1,'t'),"
        " ('p3','alice','openai','meh too','2026-05-01T00:00:00Z',100,1,'t'),"
        " ('p4','openai','openai','org news','2026-06-10T00:00:00Z',500,NULL,'t'),"
        " ('p5','alice','openai','ancient','2025-01-01T00:00:00Z',9000,1,'t')"
    )
    # blogs: RFC-822 in-window, ISO in-window, junk date (counted), old RFC-822
    c.execute(
        "INSERT INTO blog_posts (publisher, lab_key, url, title, published_at, retrieved_at)"
        " VALUES"
        " ('openai','openai','https://x/a','A','Thu, 16 Jul 2026 16:00:00 GMT','t'),"
        " ('meta','meta_fair','https://x/b','B','2026-05-05','t'),"
        " ('qwen','qwen','https://x/c','C','not a date at all','t'),"
        " ('openai','openai','https://x/d','D','Mon, 01 Jan 2024 00:00:00 GMT','t')"
    )
    # podcasts: one in-window, one out
    c.execute(
        "INSERT INTO podcast_episodes (show, title, natural_key, published_at, retrieved_at)"
        " VALUES ('dwarkesh','Ep in','k1','2026-07-01T00:00:00Z','t'),"
        " ('dwarkesh','Ep out','k2','2026-01-01T00:00:00Z','t')"
    )
    # model usage: one riser, one faller (percentiles swap between the two dates)
    c.execute(
        "INSERT INTO model_usage (model_slug, canonical_key, lab_key, observed_date,"
        " view, prompt_tokens, completion_tokens, requests, source, observed_at) VALUES"
        " ('m1','lab/m1','openai','2026-04-01','month',10,0,1,'live','t'),"
        " ('m1','lab/m1','openai','2026-07-15','month',1000,0,1,'live','t'),"
        " ('m2','lab/m2','meta_fair','2026-04-01','month',500,0,1,'live','t'),"
        " ('m2','lab/m2','meta_fair','2026-07-15','month',20,0,1,'live','t')"
    )
    c.commit()
    return c


def _people(conn):
    ranked = [Scored("alice lead", 0.9, {}), Scored("bob quiet", 0.5, {})]
    return rw.top_people(conn, ranked, n=40), ranked


def test_cohort_of_quadrants():
    # high score: active-this-year -> active_core; else established
    assert rw.cohort_of(0.9, 2026, as_of_year=2026, score_floor=0.3) == "active_core"
    assert rw.cohort_of(0.9, 2024, as_of_year=2026, score_floor=0.3) == "established"
    assert rw.cohort_of(0.9, None, as_of_year=2026, score_floor=0.3) == "established"
    # low score: active -> rising (the layer-below); else dormant
    assert rw.cohort_of(0.05, 2026, as_of_year=2026, score_floor=0.3) == "rising"
    assert rw.cohort_of(0.05, 2023, as_of_year=2026, score_floor=0.3) == "dormant"
    assert rw.cohort_of(0.05, None, as_of_year=2026, score_floor=0.3) == "dormant"


def test_top_people_attaches_entity_and_lab(conn):
    people, _ = _people(conn)
    assert [(p.rank, p.name, p.entity_id, p.lab) for p in people] == [
        (1, "alice lead", 1, "openai"),
        (2, "bob quiet", 2, "meta_fair"),
    ]


def test_window_boundary_is_inclusive(conn):
    people, ranked = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90,
                        register_names=[z.name for z in ranked])
    titles = {p.title for p in w.papers}
    assert "Boundary paper" in titles  # cutoff day itself is IN
    assert "Too old paper" not in titles  # one day earlier is OUT


def test_velocity_ordering_and_attention_join(conn):
    people, ranked = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90)
    hot = w.papers[0]
    assert hot.title == "Hot recent paper"
    assert (hot.hn_points, hot.hn_comments, hot.hf_features) == (100, 50, 2)
    assert hot.top_authors == ("alice lead",)  # matched; Stranger Danger did NOT mint
    # velocity = 100 + 50 + 25*2 + 40*1 = 240
    assert hot.velocity == 240.0
    # deterministic: same call twice -> identical tuple
    w2 = rw.window_items(conn, people, as_of=AS_OF, days=90)
    assert w.papers == w2.papers and w.posts == w2.posts


def test_post_engagement_vs_handle_median(conn):
    people, _ = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90)
    top = w.posts[0]
    # alice likes [100,100,300,9000] -> TRUE median = avg(100,300) = 200; p1 = 300 -> 1.5x
    # (shared true-median helper, matches the extraction gate this previews)
    assert top.post_id == "p1" and top.engagement == 1.5
    assert top.person == "alice lead"
    org = next(p for p in w.posts if p.post_id == "p4")
    assert org.person is None  # org post stays org
    assert all(p.post_id != "p5" for p in w.posts)  # out of window


def test_blog_dates_parsed_and_junk_counted(conn):
    people, _ = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90)
    assert {b.title for b in w.blogs} == {"A", "B"}  # RFC-822 + ISO in-window
    assert w.blogs_unparsed == 1  # the junk row is counted, not silently dropped
    assert w.blogs[0].published == "2026-07-16"  # RFC-822 parsed correctly


def test_register_overlap_stat(conn):
    people, ranked = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90,
                        register_names=[z.name for z in ranked])
    assert w.n_recent_authors == 3  # alice, stranger, nobody
    assert w.n_register_authors == 1  # only alice is in the register


def test_person_rollup_orders_active_first(conn):
    people, ranked = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90)
    acts = rw.person_rollup(w, people)
    assert acts[0].person.name == "alice lead"
    assert acts[0].n_papers == 1 and acts[0].n_posts == 3  # p1,p2,p3 (p5 out, p4 org)
    assert acts[0].best_item == "Hot recent paper"
    assert acts[1].n_papers == 0 and acts[1].n_posts == 0  # bob quiet


def test_model_movers(conn):
    risers, fallers = rw.model_movers(conn, as_of=AS_OF)
    assert [s.canonical_key for s in risers] == ["lab/m1"]
    assert [s.canonical_key for s in fallers] == ["lab/m2"]


def test_render_markdown_has_all_sections(conn):
    people, ranked = _people(conn)
    w = rw.window_items(conn, people, as_of=AS_OF, days=90,
                        register_names=[z.name for z in ranked])
    acts = rw.person_rollup(w, people)
    risers, fallers = rw.model_movers(conn, as_of=AS_OF)
    md = rw.render_markdown(w, people, acts, risers, fallers)
    for needle in (
        "attention-velocity",
        "Hot recent paper",
        "alice lead",
        "Register overlap, read honestly",
        "Adoption movers",
        "Honest caveats",
        "1 blog rows had unparseable feed dates",
    ):
        assert needle in md, f"missing: {needle}"
