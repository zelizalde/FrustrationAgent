import pytest

from frustration_agent.paths import DB
from frustration_agent.tools import compare_sites, lookup_residue


pytestmark = pytest.mark.skipif(not DB.exists(), reason="residue index is not on this machine")


def test_known_allosteric_residue():
    row = lookup_residue("casbench", "11ba", "A", 14)
    assert row["found"] is True
    assert row["site_label"] == "allosteric"
    assert row["frustration_class"] == "2"
    assert row["pred_binding_score"] == "0.662109"


def test_missing_structure():
    row = lookup_residue("casbench", "9zzz", "A", 10)
    assert row["found"] is False


def test_blank_binding_score_stays_blank():
    row = lookup_residue("casbench", "1a9x", "A", 1038)
    assert row["found"] is True
    assert row["pred_binding_score"] == ""
    assert row["frustraiseq"] == ""


def test_compare_counts():
    result = compare_sites("casbench", "11ba")
    assert result["found"] is True
    assert result["counts"]["allosteric"] == 11
    assert result["counts"]["catalytic"] == 58
