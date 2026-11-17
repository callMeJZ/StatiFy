import pytest

from app.analysis.regression import (
    RegressionConditions,
    RegressionError,
    SimpleLinearRegressionResult,
    compute_simple_linear_regression,
)


def test_perfect_positive_linear():
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]
    result = compute_simple_linear_regression("x", "y", x, y)

    assert isinstance(result, SimpleLinearRegressionResult)
    assert result.predictor == "x"
    assert result.outcome == "y"
    assert result.n == 5
    assert result.slope == pytest.approx(2.0)
    assert result.intercept == pytest.approx(0.0)
    assert result.r_squared == pytest.approx(1.0)
    assert result.adjusted_r_squared == pytest.approx(1.0)
    assert result.significant is False
    assert result.inference_available is False
    assert result.f_p_value is None
    assert result.t_p_value is None
    assert "Inference unavailable" in result.decision


def test_significant_regression():
    # Linear relationship y ≈ 2x with minor noise
    x = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    y = [2.2, 3.8, 6.1, 7.9, 10.2, 12.1, 13.9, 16.2, 17.8, 20.1]
    result = compute_simple_linear_regression("x", "y", x, y, alpha=0.05)

    assert result.significant is True
    assert 0.0 < result.r_squared < 1.0
    assert result.slope == pytest.approx(2.0, abs=0.1)
    assert result.f_p_value < 0.05
    assert result.t_p_value < 0.05
    assert "Reject the null hypothesis" in result.decision


def test_not_significant_regression():
    # Random scatter data with no meaningful linear relationship
    x = [1, 2, 3, 4, 5]
    y = [5, 3, 7, 2, 8]
    result = compute_simple_linear_regression("x", "y", x, y, alpha=0.05)

    assert result.significant is False
    assert result.f_p_value >= 0.05
    assert result.t_p_value >= 0.05
    assert "Fail to reject the null hypothesis" in result.decision


def test_negative_slope():
    # Linear relationship with negative slope: y = -2x + 12
    x = [1, 2, 3, 4, 5]
    y = [10, 8, 6, 4, 2]
    result = compute_simple_linear_regression("x", "y", x, y)

    assert result.slope == pytest.approx(-2.0)
    assert result.intercept == pytest.approx(12.0)
    assert result.r_squared == pytest.approx(1.0)
    assert result.significant is False
    assert result.inference_available is False
    assert result.f_p_value is None
    assert result.t_p_value is None
    assert "decrease" in result.interpretation


def test_rejects_fewer_than_three_observations():
    with pytest.raises(RegressionError) as exc_info:
        compute_simple_linear_regression("x", "y", [1.0, 2.0], [2.0, 4.0])
    assert "at least 3" in str(exc_info.value)


def test_rejects_zero_variance_predictor():
    with pytest.raises(RegressionError) as exc_info:
        compute_simple_linear_regression("x", "y", [3.0, 3.0, 3.0, 3.0], [1.0, 2.0, 3.0, 4.0])
    assert "zero variance" in str(exc_info.value)


def test_rejects_unequal_lengths():
    with pytest.raises(RegressionError) as exc_info:
        compute_simple_linear_regression("x", "y", [1.0, 2.0, 3.0], [1.0, 2.0])
    assert "equal numbers of observations" in str(exc_info.value)


def test_equation_format():
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]
    result = compute_simple_linear_regression("x", "y", x, y)

    assert "Ŷ =" in result.equation
    assert f"{result.slope:.4f}" in result.equation


def test_fitted_line_endpoints():
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]
    result = compute_simple_linear_regression("x", "y", x, y)

    assert result.fitted_line["x_min"] == min(x)
    assert result.fitted_line["x_max"] == max(x)
    assert result.fitted_line["y_min"] == pytest.approx(result.intercept + result.slope * min(x))
    assert result.fitted_line["y_max"] == pytest.approx(result.intercept + result.slope * max(x))


def test_confidence_interval_contains_slope():
    x = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    y = [2.2, 3.8, 6.1, 7.9, 10.2, 12.1, 13.9, 16.2, 17.8, 20.1]
    result = compute_simple_linear_regression("x", "y", x, y)

    lower, upper = result.slope_confidence_interval
    assert lower <= result.slope <= upper
    assert lower < upper


def test_non_causal_interpretation():
    # Significant case
    res_sig = compute_simple_linear_regression("x", "y", [1, 2, 3, 4, 5], [2, 4, 6, 8, 10])
    assert "causes" not in res_sig.interpretation.lower()
    assert "cause" not in res_sig.interpretation.lower()
    assert "association" in res_sig.interpretation.lower() or "predicted" in res_sig.interpretation.lower()

    # Non-significant case
    res_nonsig = compute_simple_linear_regression("x", "y", [1, 2, 3, 4, 5], [5, 3, 7, 2, 8])
    assert "causes" not in res_nonsig.interpretation.lower()
    assert "cause" not in res_nonsig.interpretation.lower()
    assert "association" in res_nonsig.interpretation.lower() or "predicted" in res_nonsig.interpretation.lower()


def test_r_squared_note_strength():
    x = [1, 2, 3, 4, 5]
    y = [2, 4, 6, 8, 10]
    result = compute_simple_linear_regression("x", "y", x, y)

    assert "strong" in result.conditions.r_squared_note.lower()


def test_observed_values_returned():
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    y = [2.0, 4.0, 6.0, 8.0, 10.0]
    result = compute_simple_linear_regression("x_col", "y_col", x, y)

    assert result.observed_x == x
    assert result.observed_y == y
