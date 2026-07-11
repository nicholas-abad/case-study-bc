"""extract_arxiv_ids: every link form HN actually carries, and the non-matches."""

from frontier_intel.ingestion.hn.extract import extract_arxiv_ids


def hit(url=None, title="A story", story_text=None) -> dict:
    return {"url": url, "title": title, "story_text": story_text, "objectID": "1"}


# ------------------------------------------------------------------ url forms
def test_abs_url():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/abs/2312.00752")) == {"2312.00752"}


def test_pdf_url_with_version_and_suffix():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/pdf/2312.00752v2.pdf")) == {"2312.00752"}


def test_html_renderer_url():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/html/2401.02385v1")) == {"2401.02385"}


def test_versioned_abs_url_strips_version():
    assert extract_arxiv_ids(hit(url="http://arxiv.org/abs/2111.00396v3")) == {"2111.00396"}


def test_old_style_url():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/abs/cs/0301012")) == {"cs/0301012"}


def test_old_style_with_subclass_and_version():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/abs/math.GT/0309136v2")) == {
        "math.GT/0309136"
    }


def test_url_with_query_params():
    assert extract_arxiv_ids(hit(url="https://arxiv.org/abs/2312.00752?context=cs.LG")) == {
        "2312.00752"
    }


def test_doi_url():
    assert extract_arxiv_ids(hit(url="https://doi.org/10.48550/arXiv.2312.00752")) == {"2312.00752"}


# --------------------------------------------------------------------- titles
def test_textual_arxiv_id_in_title():
    got = extract_arxiv_ids(hit(title="Mamba: Linear-Time Sequence Modeling (arXiv:2312.00752)"))
    assert got == {"2312.00752"}


def test_plain_decimal_in_title_does_not_match():
    assert extract_arxiv_ids(hit(title="Show HN: I saved 2312.00752 dollars on GPUs")) == set()


def test_invalid_yymm_rejected():
    # month 13 cannot pass VALID_YYMM even with an arXiv hint
    assert extract_arxiv_ids(hit(title="see arXiv:2313.00752")) == set()


# ----------------------------------------------------------------- story_text
def test_html_escaped_story_text():
    text = (
        "We wrote up the results here: "
        '<a href="https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;2402.17764" '
        'rel="nofollow">https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;2402.17764</a> '
        "&mdash; feedback welcome."
    )
    assert extract_arxiv_ids(hit(url=None, title="Ask HN: 1-bit LLMs?", story_text=text)) == {
        "2402.17764"
    }


def test_multi_link_hit_yields_multiple_ids():
    text = (
        "Comparing https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;2312.00752 with "
        "https:&#x2F;&#x2F;arxiv.org&#x2F;pdf&#x2F;2111.00396v3"
    )
    got = extract_arxiv_ids(hit(title="S4 vs Mamba (arXiv:2401.02385)", story_text=text))
    assert got == {"2312.00752", "2111.00396", "2401.02385"}


def test_non_arxiv_hit_empty():
    got = extract_arxiv_ids(
        hit(
            url="https://example.com/blog/attention-is-all-you-need",
            title="Attention Is All You Need, revisited",
            story_text="No papers linked here, just vibes. Version 2.0 shipped 2024.",
        )
    )
    assert got == set()


def test_missing_fields_tolerated():
    assert extract_arxiv_ids({"objectID": "1"}) == set()
