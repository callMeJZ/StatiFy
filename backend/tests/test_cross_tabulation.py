import pytest

from app.analysis.cross_tabulation import cross_tabulate


def test_cross_tabulate_hand_verified_example():
    # F: 2 High, 0 Low   M: 2 High, 1 Low
    pairs = [("M", "High"), ("M", "Low"), ("F", "High"), ("F", "High"), ("M", "High")]
    table = cross_tabulate("gender", "satisfaction", pairs)

    assert table.row_labels == ["F", "M"]
    assert table.column_labels == ["High", "Low"]
    assert table.observed == [[2, 0], [2, 1]]
    assert table.row_totals == [2, 3]
    assert table.column_totals == [4, 1]
    assert table.grand_total == 5


def test_cross_tabulate_percentages():
    pairs = [("M", "High"), ("M", "Low"), ("F", "High"), ("F", "High"), ("M", "High")]
    table = cross_tabulate("gender", "satisfaction", pairs)

    # row percentages: within each row, sums to 100
    assert table.row_percentages[0] == [100.0, 0.0]  # F row
    assert table.row_percentages[1] == pytest.approx([66.67, 33.33], abs=0.01)  # M row

    # column percentages: within each column, sums to 100
    assert table.column_percentages[0][0] == pytest.approx(50.0)  # F,High / High total
    assert table.column_percentages[1][1] == pytest.approx(100.0)  # M,Low / Low total

    # total percentages: sums to 100 across the whole table
    total = sum(cell for row in table.total_percentages for cell in row)
    assert total == pytest.approx(100.0, abs=0.1)


def test_cross_tabulate_empty_input():
    table = cross_tabulate("a", "b", [])
    assert table.row_labels == []
    assert table.column_labels == []
    assert table.grand_total == 0


def test_cross_tabulate_single_category_each():
    table = cross_tabulate("a", "b", [("x", "y"), ("x", "y")])
    assert table.observed == [[2]]
    assert table.row_totals == [2]
    assert table.column_totals == [2]
