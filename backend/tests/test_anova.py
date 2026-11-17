import pytest

from app.analysis.anova import (
    AnovaConditions,
    AnovaError,
    GroupSummary,
    LeveneResult,
    OneWayAnovaResult,
    PostHocComparison,
    compute_one_way_anova,
)


def test_anova_significant_difference():
    # 3 groups with clearly different means
    groups = {
        "A": [1.0, 2.0, 3.0],
        "B": [4.0, 5.0, 6.0],
        "C": [7.0, 8.0, 9.0],
    }
    result = compute_one_way_anova("score", "group", groups, alpha=0.05)

    assert isinstance(result, OneWayAnovaResult)
    assert result.numerical_variable == "score"
    assert result.grouping_variable == "group"
    assert result.significant is True
    assert result.f_statistic > 0
    assert result.f_statistic == pytest.approx(27.0)
    assert result.df_between == 2
    assert result.df_within == 6
    assert result.k_groups == 3
    assert result.n_total == 9
    assert result.ss_between == pytest.approx(54.0)
    assert result.ss_within == pytest.approx(6.0)
    assert result.ms_between == pytest.approx(27.0)
    assert result.ms_within == pytest.approx(1.0)
    assert result.post_hoc is not None
    assert result.decision == "Reject the null hypothesis."
    assert "statistically significant difference" in result.interpretation


def test_anova_not_significant():
    # 3 groups with similar means
    groups = {
        "A": [5.0, 5.0, 5.0],
        "B": [5.0, 5.0, 6.0],
        "C": [5.0, 6.0, 5.0],
    }
    result = compute_one_way_anova("score", "group", groups, alpha=0.05)

    assert isinstance(result, OneWayAnovaResult)
    assert result.significant is False
    assert result.post_hoc is None
    assert result.decision == "Fail to reject the null hypothesis."
    assert "no statistically significant difference" in result.interpretation


def test_anova_rejects_two_groups():
    # Exactly 2 groups -> AnovaError recommending t-test
    groups = {
        "A": [1.0, 2.0, 3.0],
        "B": [4.0, 5.0, 6.0],
    }
    with pytest.raises(AnovaError) as exc_info:
        compute_one_way_anova("score", "group", groups)

    msg = str(exc_info.value).lower()
    assert "t-test" in msg
    assert "only 2 were found" in msg


def test_anova_rejects_single_observation_group():
    # One group has 1 value -> AnovaError
    groups = {
        "A": [1.0],
        "B": [4.0, 5.0, 6.0],
        "C": [7.0, 8.0, 9.0],
    }
    with pytest.raises(AnovaError) as exc_info:
        compute_one_way_anova("score", "group", groups)

    msg = str(exc_info.value)
    assert "fewer than 2 observations" in msg
    assert "Group 'A'" in msg


def test_anova_group_summaries_correct():
    # Verify group summary n, mean, std_dev, min, max for a known dataset
    groups = {
        "GroupA": [10.0, 20.0, 30.0],
        "GroupB": [40.0, 50.0, 60.0],
        "GroupC": [70.0, 80.0, 90.0],
    }
    result = compute_one_way_anova("measurement", "category", groups)

    assert len(result.group_summaries) == 3
    summaries = {s.label: s for s in result.group_summaries}
    assert set(summaries.keys()) == {"GroupA", "GroupB", "GroupC"}

    # GroupA: values 10, 20, 30 -> mean=20, std=10, min=10, max=30
    assert summaries["GroupA"].n == 3
    assert summaries["GroupA"].mean == pytest.approx(20.0)
    assert summaries["GroupA"].std_dev == pytest.approx(10.0)
    assert summaries["GroupA"].minimum == pytest.approx(10.0)
    assert summaries["GroupA"].maximum == pytest.approx(30.0)

    # GroupB: values 40, 50, 60 -> mean=50, std=10, min=40, max=60
    assert summaries["GroupB"].n == 3
    assert summaries["GroupB"].mean == pytest.approx(50.0)
    assert summaries["GroupB"].std_dev == pytest.approx(10.0)
    assert summaries["GroupB"].minimum == pytest.approx(40.0)
    assert summaries["GroupB"].maximum == pytest.approx(60.0)

    # GroupC: values 70, 80, 90 -> mean=80, std=10, min=70, max=90
    assert summaries["GroupC"].n == 3
    assert summaries["GroupC"].mean == pytest.approx(80.0)
    assert summaries["GroupC"].std_dev == pytest.approx(10.0)
    assert summaries["GroupC"].minimum == pytest.approx(70.0)
    assert summaries["GroupC"].maximum == pytest.approx(90.0)


def test_anova_post_hoc_bonferroni():
    # Significant ANOVA with 3 groups: verify post_hoc has 3 comparisons, bonferroni_alpha = 0.05/3
    groups = {
        "A": [1.0, 2.0, 3.0],
        "B": [4.0, 5.0, 6.0],
        "C": [7.0, 8.0, 9.0],
    }
    alpha = 0.05
    result = compute_one_way_anova("score", "group", groups, alpha=alpha)

    assert result.post_hoc is not None
    assert len(result.post_hoc) == 3

    expected_bonferroni = alpha / 3  # 3 * (3 - 1) / 2 = 3 comparisons
    for comp in result.post_hoc:
        assert isinstance(comp, PostHocComparison)
        assert comp.bonferroni_alpha == pytest.approx(expected_bonferroni, abs=1e-5)
        assert isinstance(comp.significant, bool)
        assert isinstance(comp.t_statistic, float)
        assert isinstance(comp.p_value, float)

    pairs = [(c.group1, c.group2) for c in result.post_hoc]
    assert pairs == [("A", "B"), ("A", "C"), ("B", "C")]

    diffs = {f"{c.group1}-{c.group2}": c.mean_difference for c in result.post_hoc}
    assert diffs["A-B"] == pytest.approx(-3.0)
    assert diffs["A-C"] == pytest.approx(-6.0)
    assert diffs["B-C"] == pytest.approx(-3.0)


def test_anova_non_causal_interpretation():
    # Spec requirement: non-causal language throughout interpretations
    groups_sig = {
        "A": [1.0, 2.0, 3.0],
        "B": [4.0, 5.0, 6.0],
        "C": [7.0, 8.0, 9.0],
    }
    res_sig = compute_one_way_anova("score", "group", groups_sig)
    assert "causes" not in res_sig.interpretation.lower()
    assert "caused" not in res_sig.interpretation.lower()
    assert "causal" not in res_sig.interpretation.lower()

    groups_nonsig = {
        "A": [5.0, 5.0, 5.0],
        "B": [5.0, 5.0, 6.0],
        "C": [5.0, 6.0, 5.0],
    }
    res_nonsig = compute_one_way_anova("score", "group", groups_nonsig)
    assert "causes" not in res_nonsig.interpretation.lower()
    assert "caused" not in res_nonsig.interpretation.lower()
    assert "causal" not in res_nonsig.interpretation.lower()


def test_anova_conditions_report_levene():
    # Verify conditions and Levene's test fields exist and are populated
    groups = {
        "A": [2.0, 4.0, 6.0, 8.0],
        "B": [3.0, 5.0, 7.0, 9.0],
        "C": [1.0, 3.0, 5.0, 7.0],
    }
    result = compute_one_way_anova("score", "group", groups)
    cond = result.conditions

    assert isinstance(cond, AnovaConditions)
    assert cond.groups_sufficient is True
    assert cond.observations_sufficient is True
    assert isinstance(cond.levene_test, LeveneResult)
    assert hasattr(cond.levene_test, "f_statistic")
    assert hasattr(cond.levene_test, "p_value")
    assert hasattr(cond.levene_test, "equal_variances")
    assert isinstance(cond.levene_test.f_statistic, float)
    assert isinstance(cond.levene_test.p_value, float)
    assert isinstance(cond.levene_test.equal_variances, bool)
    assert isinstance(cond.variance_note, str)
    assert "Levene's test" in cond.variance_note
    assert isinstance(cond.normality_notes, dict)
    assert set(cond.normality_notes.keys()) == {"A", "B", "C"}


def test_anova_rejects_fewer_than_three_groups():
    # 1 group
    groups_one = {"A": [1.0, 2.0, 3.0]}
    with pytest.raises(AnovaError) as exc_one:
        compute_one_way_anova("score", "group", groups_one)
    assert "at least 3 groups" in str(exc_one.value).lower()
    assert "only 1 were found" in str(exc_one.value).lower()

    # 0 groups
    groups_zero = {}
    with pytest.raises(AnovaError) as exc_zero:
        compute_one_way_anova("score", "group", groups_zero)
    assert "at least 3 groups" in str(exc_zero.value).lower()
    assert "only 0 were found" in str(exc_zero.value).lower()


def test_anova_zero_within_group_variance():
    # Edge case: zero within-group variance (all values in each group are identical)
    groups = {
        "A": [2.0, 2.0],
        "B": [4.0, 4.0],
        "C": [6.0, 6.0],
    }
    with pytest.raises(AnovaError, match="Within-group variance is zero"):
        compute_one_way_anova("score", "group", groups)


def test_anova_custom_alpha():
    # Edge case: custom alpha propagation to Bonferroni post-hoc
    groups = {
        "A": [1.0, 2.0, 3.0],
        "B": [4.0, 5.0, 6.0],
        "C": [7.0, 8.0, 9.0],
    }
    custom_alpha = 0.01
    result = compute_one_way_anova("score", "group", groups, alpha=custom_alpha)
    assert result.alpha == custom_alpha
    assert result.post_hoc is not None
    for comp in result.post_hoc:
        assert comp.bonferroni_alpha == pytest.approx(custom_alpha / 3, abs=1e-5)


def test_anova_normality_note_large_sample():
    # Group with n >= 30 receives Central Limit Theorem note
    groups = {
        "Small1": [float(x) for x in range(35)],
        "Small2": [float(x + 2) for x in range(35)],
        "Large": [float(x + 4) for x in range(35)],
    }
    result = compute_one_way_anova("score", "group", groups)
    assert "Central Limit Theorem" in result.conditions.normality_notes["Large"]
    assert "does not verify normality" in result.conditions.normality_notes["Small1"]
