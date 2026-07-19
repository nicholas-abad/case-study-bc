"""blog.parse: RSS/Atom byline extraction — the brittle bit, tested offline
against fixture feeds (no network)."""

from __future__ import annotations

from frontier_intel.ingestion.blog.parse import (
    BlogPost,
    build_author_records,
    extract_bylines,
    extract_jsonld_meta,
    extract_post_links,
    extract_written_by,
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


def test_lone_titlecase_phrase_is_not_a_byline():
    # review finding: a fake byline permanently pollutes the register — a LONE
    # title-case <em> phrase must never pass (precision over recall: genuine
    # single-author em bylines are a documented miss)
    for probe in (
        "<em>Constitutional AI</em>",
        "<em>Scaling Monosemanticity</em>",
        "<em>New York Times</em>",
        "<em>Ada Byron</em>",
    ):
        assert extract_bylines(probe) == [], probe


def test_org_shaped_parts_rejected_in_em_bylines():
    assert extract_bylines("<em>Ada Byron, Research Team</em>") == []


def test_extract_post_links_preserves_document_order():
    # newest-first document order must survive (a sorted order would cap
    # alphabetically and permanently skip late-alphabet slugs — review finding)
    idx = '<a href="/blog/zeta-newest">n</a><a href="/blog/alpha-oldest">o</a>'
    assert extract_post_links(idx, "/blog/") == ["/blog/zeta-newest", "/blog/alpha-oldest"]


# --- JSON-LD (DeepMind pattern — NB: unquoted script attributes) -------------

LDJSON_NAMED = (
    "<script type=application/ld+json>"  # unquoted attrs, as DeepMind serves them
    '{"@type": "BlogPosting", "articleSection": "Responsibility & Safety",'
    ' "author": [{"@type": "Person", "name": "Four Flynn"},'
    ' {"@type": "Person", "name": "Rohin Shah"}]}'
    "</script>"
)
LDJSON_ORG = (
    '<script type="application/ld+json">'
    '{"@type": "BlogPosting", "author": {"@type": "Organization", "name": "SIMA team"}}'
    "</script>"
)


def test_jsonld_named_persons_and_section_with_unquoted_attrs():
    authors, section = extract_jsonld_meta(LDJSON_NAMED)
    assert authors == ["Four Flynn", "Rohin Shah"]
    assert section == "Responsibility & Safety"


def test_jsonld_organization_author_yields_no_person():
    authors, section = extract_jsonld_meta(LDJSON_ORG)
    assert authors == [] and section is None


def test_jsonld_malformed_json_is_skipped():
    assert extract_jsonld_meta("<script type=application/ld+json>{oops</script>") == ([], None)


# --- "Written by:" (Meta pattern — names in the SECOND italic span) ----------

META_BYLINE = (
    "<p><i>Written by:</i><br /><i>Yee Jiun Song, Andrew Tulloch, Harikrishna Reddy, "
    "CQ Tang, Vijay Thakkar</i></p>"
)


def test_written_by_extracts_the_name_list():
    assert extract_written_by(META_BYLINE) == [
        "Yee Jiun Song",
        "Andrew Tulloch",
        "Harikrishna Reddy",
        "CQ Tang",
        "Vijay Thakkar",
    ]


def test_written_by_rejects_org_level_byline():
    html = "<p><i>Written by:</i><br /><i>Meta Superintelligence Labs</i></p>"
    assert extract_written_by(html) == []


def test_written_by_absent_returns_empty():
    assert extract_written_by("<p>no byline here</p>") == []


# --- feed categories (OpenAI RSS CDATA + Atom term attribute) ----------------

RSS_CAT = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item><title>Post A</title><link>https://x/a</link>
    <category><![CDATA[Research]]></category></item>
  <item><title>Post B</title><link>https://x/b</link></item>
</channel></rss>"""

ATOM_CAT = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry><title>Post C</title><link href="https://x/c"/>
    <category term="Alignment"/></entry>
</feed>"""


def test_feed_category_rss_cdata_and_absent():
    posts = parse_feed(RSS_CAT)
    assert posts[0].category == "Research" and posts[1].category is None


def test_feed_category_atom_term_attribute():
    assert parse_feed(ATOM_CAT)[0].category == "Alignment"


def test_extract_post_urls_absolute_nested():
    from frontier_intel.ingestion.blog.parse import extract_post_urls

    html = (
        '<a href="https://about.fb.com/news/2026/06/inside-meta-data-center/">x</a>'
        '<a href="https://about.fb.com/news/2026/06/inside-meta-data-center/">dup</a>'
        '<a href="https://about.fb.com/news/">index root</a>'
        '<a href="https://about.fb.com/news/2026/05/other-post">y</a>'
    )
    urls = extract_post_urls(html, r'href="(https://about\.fb\.com/news/20\d{2}/\d{2}/[^"#?]+)"')
    assert urls == [
        "https://about.fb.com/news/2026/06/inside-meta-data-center",
        "https://about.fb.com/news/2026/05/other-post",
    ]  # deduped, root dropped, document order, trailing slash normalized
