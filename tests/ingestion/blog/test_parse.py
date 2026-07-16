"""blog.parse: RSS/Atom byline extraction — the brittle bit, tested offline
against fixture feeds (no network)."""

from __future__ import annotations

from frontier_intel.ingestion.blog.parse import (
    BlogPost,
    build_author_records,
    extract_bylines,
    extract_post_links,
    parse_feed,
)

RSS = """<?xml version="1.0"?>
<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <channel>
    <title>Lab Blog</title>
    <item>
      <title>Scaling interpretability</title>
      <link>https://lab.example/posts/interp</link>
      <pubDate>Mon, 01 Jun 2026 00:00:00 GMT</pubDate>
      <dc:creator>Chris Olah</dc:creator>
    </item>
    <item>
      <title>Another post</title>
      <link>https://lab.example/posts/two</link>
      <pubDate>Tue, 15 Apr 2026 00:00:00 GMT</pubDate>
      <dc:creator>Chris Olah</dc:creator>
      <author>press@lab.example</author>
    </item>
  </channel>
</rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Lab Blog</title>
  <entry>
    <title>New model release</title>
    <link href="https://lab.example/atom/one" rel="alternate"/>
    <published>2026-05-20T10:00:00Z</published>
    <author><name>Jane Researcher</name></author>
    <author><name>Sam Engineer</name></author>
  </entry>
</feed>"""


def test_parses_rss_with_dc_creator():
    posts = parse_feed(RSS)
    assert len(posts) == 2
    p = posts[0]
    assert p.title == "Scaling interpretability"
    assert p.url == "https://lab.example/posts/interp"
    assert p.published == "Mon, 01 Jun 2026 00:00:00 GMT"
    assert p.authors == ("Chris Olah",)


def test_rss_email_author_is_dropped():
    # second item has a dc:creator name + an email <author>; only the name survives
    posts = parse_feed(RSS)
    assert posts[1].authors == ("Chris Olah",)


def test_parses_atom_link_href_and_multiple_authors():
    posts = parse_feed(ATOM)
    assert len(posts) == 1
    p = posts[0]
    assert p.url == "https://lab.example/atom/one"  # href attr, not text
    assert p.published == "2026-05-20T10:00:00Z"
    assert p.authors == ("Jane Researcher", "Sam Engineer")


def test_malformed_xml_returns_empty_not_raises():
    assert parse_feed("<rss><channel><item>unclosed") == []
    assert parse_feed("not xml at all") == []


def test_build_author_records_dedupes_and_counts():
    recs = build_author_records(parse_feed(RSS))
    assert len(recs) == 1  # Chris Olah on both items → one record
    olah = recs[0]
    assert olah.name == "Chris Olah" and olah.n_posts == 2
    assert olah.latest == "Mon, 01 Jun 2026 00:00:00 GMT"  # first-seen (newest) date


def test_build_author_records_preserves_first_seen_spelling_and_order():
    posts = [
        BlogPost("a", "u1", "2026-01", ("Yann LeCun",)),
        BlogPost("b", "u2", "2026-02", ("yann lecun",)),  # spelling drift → same person
        BlogPost("c", "u3", "2026-03", ("Ada Byron",)),
    ]
    recs = build_author_records(posts)
    assert [r.name for r in recs] == ["Yann LeCun", "Ada Byron"]  # deduped, ordered
    assert recs[0].n_posts == 2


# --- HTML path (for feed-less labs like Anthropic) -------------------------

# The real Anthropic byline shape (from www.anthropic.com/research/claude-plays-robotics).
POST_WITH_BYLINE = (
    '<p class="Body-module__footnote"><em>Shmuel Berman, Michael Ilie, Jia Deng, '
    "and Daniel Freeman</em></p><p>Do language models' strengths transfer…</p>"
)
# A post whose only <em>s are body emphasis + a prose byline — the honest misses.
POST_NO_CLEAN_BYLINE = (
    "<p><em>In this post, Laura Luebbert argues that we need to make biological data "
    "infrastructure more agent-friendly, as a broad case study.</em></p>"
    "<p>We measured <em>value axes</em> and whether a model is <em>conscious</em>.</p>"
)
INDEX = (
    '<a href="/research/claude-plays-robotics">x</a>'
    '<a href="/research/global-workspace">y</a>'
    '<a href="/research">Research</a>'  # bare root — must be dropped
)


def test_extract_post_links_dedupes_and_drops_root():
    assert extract_post_links(INDEX, "/research/") == [
        "/research/claude-plays-robotics",
        "/research/global-workspace",
    ]


def test_extract_bylines_reads_the_em_name_list():
    assert extract_bylines(POST_WITH_BYLINE) == [
        "Shmuel Berman",
        "Michael Ilie",
        "Jia Deng",
        "Daniel Freeman",
    ]


def test_extract_bylines_rejects_emphasis_and_prose():
    # a documented limitation: a prose byline ("… Laura Luebbert argues …") and body
    # emphasis are NOT name-lists, so the free heuristic returns nothing (LLM lifts this).
    assert extract_bylines(POST_NO_CLEAN_BYLINE) == []


def test_extract_bylines_picks_the_longest_candidate():
    html = "<em>Ada Byron</em> … <em>Grace Hopper, Katherine Johnson</em>"
    assert extract_bylines(html) == ["Grace Hopper", "Katherine Johnson"]
