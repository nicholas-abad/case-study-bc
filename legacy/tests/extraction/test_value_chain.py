"""value_chain.yaml <-> TechniqueKey containment boundary (M6)."""

import typing

from frontier_intel.extraction.schemas import TechniqueKey
from frontier_intel.extraction.value_chain import load_value_chain


def test_yaml_loads_and_families_are_complete():
    families = load_value_chain()
    assert len(families) >= 10
    for fam in families.values():
        assert fam.value_accrues in {
            "training-compute",
            "inference-compute",
            "memory-bandwidth",
            "networking",
            "model-labs",
            "applications",
        }
        assert fam.direction in {"amplifies", "substitutes", "shifts"}
        assert fam.thesis


def test_schema_enum_mirrors_yaml_exactly():
    """The LLM's allowed outputs and the ticker lookup must never drift."""
    yaml_keys = set(load_value_chain().keys())
    literal_keys = set(typing.get_args(TechniqueKey))
    assert yaml_keys == literal_keys


def test_other_family_has_no_tickers():
    """The escape hatch must never map to a tradeable name."""
    assert load_value_chain()["other"].tickers == ()
