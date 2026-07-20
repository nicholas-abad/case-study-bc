"""Resolution ladder: eprint field > regex > title index."""

from frontier_intel.ingestion.arxiv.references import RawReference
from frontier_intel.ingestion.arxiv.resolve import normalize_title, resolve_ref


def ref(raw="", title=None, eprint=None):
    return RawReference(raw=raw, title=title, eprint=eprint)


def test_eprint_field_wins():
    assert resolve_ref(ref(raw="no ids here", eprint="2312.00752")) == "2312.00752"


def test_eprint_field_with_version_stripped():
    assert resolve_ref(ref(eprint="2312.00752v3")) == "2312.00752"


def test_url_form():
    assert resolve_ref(ref(raw="see https://arxiv.org/abs/2402.03300v2")) == "2402.03300"


def test_arxiv_prefix_form():
    assert resolve_ref(ref(raw="arXiv preprint arXiv:2312.00752, 2023")) == "2312.00752"


def test_old_style_id():
    assert resolve_ref(ref(raw="arXiv:cs/0301012")) == "cs/0301012"


def test_plain_decimal_does_not_match():
    assert resolve_ref(ref(raw="we sample 1234.5678 points per batch")) is None


def test_invalid_yymm_rejected():
    # month 13 is not a valid arXiv YYMM
    assert resolve_ref(ref(raw="arXiv:2313.00001")) is None


def test_old_style_eprint_field_stripped():
    """Deep-dive C2: prefix and version must be stripped, not returned raw."""
    assert resolve_ref(ref(eprint="cs/0301012v2")) == "cs/0301012"
    assert resolve_ref(ref(eprint="arXiv:cs/0301012")) == "cs/0301012"


def test_brace_protected_titles_normalize_cleanly():
    """Deep-dive C3: {M}amba must normalize to 'mamba ...', not 'm amba ...' —
    space-substituting braces silently missed the whole title index."""
    protected = normalize_title("{M}amba: Linear-{T}ime {S}equence {M}odeling")
    plain = normalize_title("Mamba: Linear-Time Sequence Modeling")
    assert protected == plain


def test_title_index_rung():
    title = "Mamba: Linear-Time Sequence Modeling with Selective State Spaces"
    index = {normalize_title(title): "2312.00752"}
    assert resolve_ref(ref(title=title), index) == "2312.00752"


def test_short_titles_skip_index():
    index = {normalize_title("short title here!!"): "9999.00001"}
    assert resolve_ref(ref(title="short title here!!"), index) is None


def test_normalize_title_stability():
    a = normalize_title("Attention Is All You Need")
    b = normalize_title("  attention is ALL you need. ")
    assert a == b
