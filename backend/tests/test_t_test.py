import pytest

from app.analysis.t_test import (
    IndependentTTestResult,
    OneSampleTTestResult,
    PairedTTestResult,
    TTestError,
    compute_independent_ttest,
    compute_one_sample_ttest,
    compute_paired_ttest,
)


# ---------------------------------------------------------------------------
# One-sample t-test tests
# ---------------------------------------------------------------------------

def test_one_sample_ttest_significant():
    """Values clearly different from reference value should yield significant=True and Reject."""
    values = [10.0, 11.0, 12.0, 13.0, 14.0]
    mu_0 = 5.0
    result = compute_one_sample_ttest("score", values, mu_0=mu_0, alpha=0.05)

    assert isinstance(result, OneSampleTTestResult)
    assert result.variable == "score"
    assert result.n == 5
    assert result.mean == pytest.approx(12.0)
    assert result.reference_value == pytest.approx(5.0)
    assert result.mean_difference == pytest.approx(7.0)
    assert result.degrees_of_freedom == 4
    assert result.t_statistic == pytest.approx(9.8995, abs=0.001)
    assert result.p_value < 0.001
    assert result.significant is True
    assert "Reject" in result.decision
    assert "significantly different" in result.interpretation
    assert result.conditions.sample_size_adequate is True


def test_one_sample_ttest_not_significant():
    """Values close to reference value should yield significant=False and Fail to reject."""
    values = [10.0, 10.0, 11.0, 10.0, 9.0]
    mu_0 = 10.0
    result = compute_one_sample_ttest("score", values, mu_0=mu_0, alpha=0.05)

    assert result.n == 5
    assert result.mean == pytest.approx(10.0)
    assert result.mean_difference == pytest.approx(0.0)
    assert result.t_statistic == pytest.approx(0.0, abs=1e-4)
    assert result.p_value == pytest.approx(1.0, abs=1e-4)
    assert result.significant is False
    assert "Fail to reject" in result.decision
    assert "no significant difference" in result.interpretation


def test_one_sample_ttest_rejects_insufficient_data():
    """Fewer than 2 observations should raise TTestError."""
    with pytest.raises(TTestError, match="requires at least 2 observations"):
        compute_one_sample_ttest("score", [10.0], mu_0=5.0)

    with pytest.raises(TTestError, match="requires at least 2 observations"):
        compute_one_sample_ttest("score", [], mu_0=5.0)


def test_one_sample_ttest_rejects_zero_variance():
    """Identical observations produce zero variance and must raise TTestError."""
    with pytest.raises(TTestError, match="standard deviation is zero"):
        compute_one_sample_ttest("score", [10.0, 10.0, 10.0, 10.0], mu_0=5.0)


def test_one_sample_ttest_confidence_interval_contains_diff():
    """The confidence interval should contain the mean difference."""
    values = [12.0, 15.0, 14.0, 11.0, 13.0, 16.0, 10.0]
    mu_0 = 10.0
    result = compute_one_sample_ttest("score", values, mu_0=mu_0, alpha=0.05)

    ci_lower, ci_upper = result.confidence_interval
    assert ci_lower < ci_upper
    assert ci_lower <= result.mean_difference <= ci_upper


# ---------------------------------------------------------------------------
# Independent-samples t-test tests
# ---------------------------------------------------------------------------

def test_independent_ttest_significant_equal_variances():
    """Two groups clearly different with equal variances use Student's variant and are significant."""
    group1 = [10.0, 11.0, 12.0, 13.0, 14.0]
    group2 = [20.0, 21.0, 22.0, 23.0, 24.0]
    result = compute_independent_ttest(
        numerical_variable="score",
        grouping_variable="treatment",
        group1_label="Control",
        group1_values=group1,
        group2_label="Treated",
        group2_values=group2,
        alpha=0.05,
    )

    assert isinstance(result, IndependentTTestResult)
    assert result.variant == "Student's t-test"
    assert result.significant is True
    assert "Reject" in result.decision
    assert result.group_labels == ["Control", "Treated"]
    assert result.group_ns == [5, 5]
    assert result.group_means == [pytest.approx(12.0), pytest.approx(22.0)]
    assert result.mean_difference == pytest.approx(-10.0)
    assert result.degrees_of_freedom == pytest.approx(8.0)
    assert result.p_value < 0.001
    assert result.conditions.levene_test.equal_variances is True


def test_independent_ttest_uses_welch_for_unequal_variances():
    """Groups with markedly different variances should automatically select Welch's t-test."""
    group1 = [10.0, 10.1, 9.9, 10.0, 10.1]
    group2 = [1.0, 50.0, 5.0, 45.0, 25.0]
    result = compute_independent_ttest(
        numerical_variable="score",
        grouping_variable="group",
        group1_label="LowVar",
        group1_values=group1,
        group2_label="HighVar",
        group2_values=group2,
        alpha=0.05,
    )

    assert result.variant == "Welch's t-test"
    assert result.conditions.levene_test.equal_variances is False
    assert "Welch's t-test" in result.conditions.variance_note


def test_independent_ttest_not_significant():
    """Similar groups should fail to reject the null hypothesis."""
    group1 = [10.0, 11.0, 12.0, 13.0, 14.0]
    group2 = [10.5, 11.5, 12.0, 12.5, 13.5]
    result = compute_independent_ttest(
        numerical_variable="score",
        grouping_variable="group",
        group1_label="GroupA",
        group1_values=group1,
        group2_label="GroupB",
        group2_values=group2,
        alpha=0.05,
    )

    assert result.significant is False
    assert "Fail to reject" in result.decision
    assert result.p_value >= 0.05


def test_independent_ttest_rejects_insufficient_per_group():
    """Groups with fewer than 2 observations must raise TTestError."""
    with pytest.raises(TTestError, match="fewer than 2 observations"):
        compute_independent_ttest(
            "score", "group", "GroupA", [10.0], "GroupB", [10.0, 12.0]
        )

    with pytest.raises(TTestError, match="fewer than 2 observations"):
        compute_independent_ttest(
            "score", "group", "GroupA", [10.0, 12.0], "GroupB", [10.0]
        )


def test_independent_ttest_non_causal_interpretation():
    """Interpretations must adhere to non-causal language guidelines ('causes' prohibited)."""
    group1 = [10.0, 11.0, 12.0, 13.0, 14.0]
    group2 = [20.0, 21.0, 22.0, 23.0, 24.0]
    result = compute_independent_ttest(
        numerical_variable="score",
        grouping_variable="treatment",
        group1_label="Control",
        group1_values=group1,
        group2_label="Treated",
        group2_values=group2,
    )

    interpretation = result.interpretation.lower()
    assert "causes" not in interpretation
    assert "caused" not in interpretation
    assert "effect of" not in interpretation


# ---------------------------------------------------------------------------
# Paired-samples t-test tests
# ---------------------------------------------------------------------------

def test_paired_ttest_significant():
    """Paired observations with a consistent, non-zero difference should be significant."""
    pre = [10.0, 12.0, 14.0, 16.0, 18.0]
    post = [15.0, 17.0, 20.0, 22.0, 24.0]
    result = compute_paired_ttest("pre_test", "post_test", pre, post, alpha=0.05)

    assert isinstance(result, PairedTTestResult)
    assert result.variable1 == "pre_test"
    assert result.variable2 == "post_test"
    assert result.n_pairs == 5
    assert result.degrees_of_freedom == 4
    assert result.mean1 == pytest.approx(14.0)
    assert result.mean2 == pytest.approx(19.6)
    assert result.mean_difference == pytest.approx(-5.6)
    assert result.significant is True
    assert "Reject" in result.decision
    assert result.p_value < 0.001
    assert "statistically significant difference" in result.interpretation

    ci_lower, ci_upper = result.confidence_interval
    assert ci_lower <= result.mean_difference <= ci_upper


def test_paired_ttest_not_significant():
    """Small random differences across paired observations should fail to reject."""
    pre = [10.0, 12.0, 14.0, 16.0, 18.0]
    post = [10.5, 11.5, 14.2, 15.8, 18.0]
    result = compute_paired_ttest("pre_test", "post_test", pre, post, alpha=0.05)

    assert result.n_pairs == 5
    assert result.significant is False
    assert "Fail to reject" in result.decision
    assert result.p_value >= 0.05


def test_paired_ttest_rejects_unequal_lengths():
    """Unequal length paired series must raise TTestError."""
    with pytest.raises(TTestError, match="equal-length paired observations"):
        compute_paired_ttest("pre", "post", [10.0, 12.0, 14.0], [10.0, 12.0])


def test_paired_ttest_rejects_single_pair():
    """Fewer than 2 pairs must raise TTestError."""
    with pytest.raises(TTestError, match="at least 2 complete pairs"):
        compute_paired_ttest("pre", "post", [10.0], [15.0])


def test_paired_ttest_rejects_zero_sd_differences():
    """When all paired differences are identical, std dev of differences is zero and raises TTestError."""
    pre = [10.0, 12.0, 14.0, 16.0, 18.0]
    post = [15.0, 17.0, 19.0, 21.0, 23.0]
    with pytest.raises(TTestError, match="standard deviation is zero"):
        compute_paired_ttest("pre", "post", pre, post)
