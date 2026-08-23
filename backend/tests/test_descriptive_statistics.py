import pytest

from app.statistics.descriptive import (
    compute_descriptive_statistics,
    frequency,
    maximum,
    mean,
    median,
    minimum,
    mode,
    percentage,
    standard_deviation,
    value_range,
    variance,
)


def test_frequency_counts_each_distinct_value():
    assert frequency(["M", "F", "M", "M"]) == {"M": 3, "F": 1}


def test_frequency_empty_input():
    assert frequency([]) == {}


def test_percentage_sums_to_one_hundred():
    result = percentage(["M", "F", "M", "M"])
    assert result == {"M": 75.0, "F": 25.0}
    assert sum(result.values()) == pytest.approx(100.0)


def test_percentage_empty_input_returns_empty_dict():
    assert percentage([]) == {}


def test_mode_single_clear_winner():
    assert mode([1, 2, 2, 3]) == [2]


def test_mode_multimodal_tie():
    assert set(mode([1, 1, 2, 2, 3])) == {1, 2}


def test_mode_no_repeats_returns_empty():
    assert mode([1, 2, 3, 4]) == []


def test_mode_single_value_is_its_own_mode():
    assert mode([5]) == [5]


def test_mean_basic():
    assert mean([1, 2, 3, 4]) == 2.5


def test_mean_empty_returns_none():
    assert mean([]) is None


def test_median_odd_count():
    assert median([3, 1, 2]) == 2


def test_median_even_count_averages_middle_two():
    assert median([1, 2, 3, 4]) == 2.5


def test_minimum_and_maximum():
    assert minimum([5, 1, 9, 3]) == 1
    assert maximum([5, 1, 9, 3]) == 9


def test_value_range():
    assert value_range([5, 1, 9, 3]) == 8


def test_variance_sample_uses_n_minus_1():
    # Known example: values 2,4,4,4,5,5,7,9 -> population variance = 4, sample variance = 32/7
    values = [2, 4, 4, 4, 5, 5, 7, 9]
    assert variance(values, sample=True) == pytest.approx(32 / 7)
    assert variance(values, sample=False) == pytest.approx(4.0)


def test_variance_sample_requires_at_least_two_values():
    assert variance([5], sample=True) is None
    assert variance([5], sample=False) == 0.0


def test_standard_deviation_is_sqrt_of_variance():
    values = [2, 4, 4, 4, 5, 5, 7, 9]
    assert standard_deviation(values, sample=False) == pytest.approx(2.0)


def test_compute_descriptive_statistics_for_numerical_column():
    stats = compute_descriptive_statistics("age", "numerical", [20, 22, 24, None, "bad"])
    assert stats.n == 4  # excludes the None (missing), keeps "bad" in n but not in numeric calcs
    assert stats.missing_count == 1
    assert stats.invalid_count == 1
    assert stats.mean == pytest.approx((20 + 22 + 24) / 3)
    assert stats.variance_type == "sample"
    assert any("could not be interpreted as numbers" in note for note in stats.notes)


def test_compute_descriptive_statistics_for_categorical_column_skips_numeric_fields():
    stats = compute_descriptive_statistics("gender", "categorical", ["M", "F", "M", None])
    assert stats.n == 3
    assert stats.missing_count == 1
    assert stats.mean is None
    assert stats.variance is None
    assert stats.frequency == {"M": 2, "F": 1}
    assert any("not computed for categorical" in note for note in stats.notes)


def test_compute_descriptive_statistics_population_variance():
    stats = compute_descriptive_statistics("score", "numerical", [2, 4, 4, 4, 5, 5, 7, 9], sample=False)
    assert stats.variance == pytest.approx(4.0)
    assert stats.variance_type == "population"


def test_compute_descriptive_statistics_insufficient_data_for_sample_variance_notes():
    stats = compute_descriptive_statistics("score", "numerical", [10], sample=True)
    assert stats.variance is None
    assert any("at least 2 numeric values" in note for note in stats.notes)
