import pytest

from app.analysis.chi_square import ChiSquareNotApplicableError, check_conditions, compute_chi_square
from app.analysis.cross_tabulation import cross_tabulate

# Reference p-values below were independently verified against scipy.stats.chi2.sf() to
# machine precision before this module dropped the scipy dependency (see chi_square.py's
# module docstring for why). They are hardcoded here so these tests never require scipy.


def test_compute_chi_square_hand_verified_2x2_example():
    # Classic 2x2: [[10,20],[20,10]], row totals 30/30, col totals 30/30 -> all expected = 15
    pairs = [("A", "Yes")] * 10 + [("A", "No")] * 20 + [("B", "Yes")] * 20 + [("B", "No")] * 10
    table = cross_tabulate("group", "response", pairs)
    result = compute_chi_square(table, alpha=0.05)

    assert result.expected == [[15.0, 15.0], [15.0, 15.0]]
    assert result.statistic == pytest.approx(100 / 15, abs=0.001)
    assert result.degrees_of_freedom == 1
    assert result.p_value == pytest.approx(0.0098232745, abs=1e-8)  # verified against scipy.stats.chi2.sf(100/15, 1)
    assert result.significant is True
    assert "significant association" in result.interpretation
    assert "causes" not in result.interpretation  # non-causal language required by spec


def test_compute_chi_square_not_significant_when_independent():
    # Perfectly proportional -> chi-square should be ~0, p ~1
    pairs = [("A", "Yes")] * 15 + [("A", "No")] * 15 + [("B", "Yes")] * 15 + [("B", "No")] * 15
    table = cross_tabulate("group", "response", pairs)
    result = compute_chi_square(table, alpha=0.05)

    assert result.statistic == pytest.approx(0.0, abs=1e-9)
    assert result.significant is False
    assert "no statistically significant" in result.interpretation


def test_compute_chi_square_requires_at_least_2x2():
    pairs = [("A", "Yes"), ("A", "No")]  # only 1 row category
    table = cross_tabulate("group", "response", pairs)
    with pytest.raises(ChiSquareNotApplicableError):
        compute_chi_square(table)


def test_compute_chi_square_conditions_met_with_adequate_counts():
    pairs = [("A", "Yes")] * 10 + [("A", "No")] * 20 + [("B", "Yes")] * 20 + [("B", "No")] * 10
    table = cross_tabulate("group", "response", pairs)
    result = compute_chi_square(table)
    assert result.conditions.met is True
    assert result.conditions.minimum_expected_count == pytest.approx(15.0)


def test_check_conditions_flags_low_expected_counts():
    # Tiny, lopsided sample -> some expected cells will be well below 5
    conditions = check_conditions([[0.5, 8.0], [0.5, 1.0]])
    assert conditions.met is False
    assert conditions.minimum_expected_count == 0.5
    assert any("below 1" in w for w in conditions.warnings)


def test_check_conditions_cochran_rule_boundary():
    # Exactly 20% below 5 (1 of 5 cells) should still pass; more than 20% should fail
    ok = check_conditions([[10, 10, 10, 10, 4]])
    assert ok.percent_cells_below_five == 20.0
    assert ok.met is True

    not_ok = check_conditions([[10, 10, 10, 4, 4]])
    assert not_ok.percent_cells_below_five == 40.0
    assert not_ok.met is False
