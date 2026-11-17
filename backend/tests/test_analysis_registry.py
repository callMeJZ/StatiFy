from app.analysis.registry import evaluate_all_analyses, validate_compatibility


def test_mean_allowed_for_numerical_variable():
    result = validate_compatibility("mean", ["numerical"])
    assert result.allowed is True
    assert result.reason is None


def test_mean_rejected_for_categorical_variable_matches_spec_example():
    result = validate_compatibility("mean", ["categorical"])
    assert result.allowed is False
    assert result.reason == "Mean is not appropriate for this categorical variable. Consider frequency or percentage analysis."


def test_frequency_allowed_for_any_type():
    for t in ["categorical", "ordinal", "numerical"]:
        assert validate_compatibility("frequency", [t]).allowed is True


def test_cross_tabulation_requires_exactly_two_variables():
    result = validate_compatibility("cross_tabulation", ["categorical"])
    assert result.allowed is False
    assert "exactly 2" in result.reason


def test_cross_tabulation_allowed_for_two_categorical_variables():
    assert validate_compatibility("cross_tabulation", ["categorical", "ordinal"]).allowed is True


def test_cross_tabulation_rejected_when_one_variable_is_numerical():
    result = validate_compatibility("cross_tabulation", ["categorical", "numerical"])
    assert result.allowed is False
    assert "does not support" in result.reason


def test_chi_square_allowed_for_two_categorical_variables():
    assert validate_compatibility("chi_square_test_of_independence", ["categorical", "categorical"]).allowed is True


def test_unclassified_variable_is_rejected():
    result = validate_compatibility("mean", [None])
    assert result.allowed is False
    assert "must be classified" in result.reason


def test_unknown_analysis_type_is_rejected():
    result = validate_compatibility("nonexistent_test", ["numerical"])
    assert result.allowed is False


def test_evaluate_all_analyses_returns_every_registered_type():
    results = evaluate_all_analyses(["categorical"])
    names = {r.analysis_type for r in results}
    assert "frequency" in names
    assert "mean" in names  # present, but should be marked not allowed
    mean_result = next(r for r in results if r.analysis_type == "mean")
    assert mean_result.allowed is False


def test_evaluate_all_analyses_sorts_allowed_first():
    results = evaluate_all_analyses(["categorical"])
    allowed_flags = [r.allowed for r in results]
    # once we hit a False, everything after should also be False (allowed-first ordering)
    first_false = allowed_flags.index(False) if False in allowed_flags else len(allowed_flags)
    assert all(allowed_flags[:first_false])
    assert not any(allowed_flags[first_false:])


# ---- New inferential analysis types ----

def test_one_sample_ttest_allowed_for_numerical():
    assert validate_compatibility("one_sample_ttest", ["numerical"]).allowed is True


def test_one_sample_ttest_rejected_for_categorical():
    result = validate_compatibility("one_sample_ttest", ["categorical"])
    assert result.allowed is False


def test_independent_ttest_allowed_for_numerical_and_categorical():
    # Either order should work (role-based validation tries permutations)
    assert validate_compatibility("independent_ttest", ["numerical", "categorical"]).allowed is True
    assert validate_compatibility("independent_ttest", ["categorical", "numerical"]).allowed is True


def test_independent_ttest_rejected_for_two_numerical():
    result = validate_compatibility("independent_ttest", ["numerical", "numerical"])
    assert result.allowed is False


def test_independent_ttest_rejected_for_two_categorical():
    result = validate_compatibility("independent_ttest", ["categorical", "categorical"])
    assert result.allowed is False


def test_paired_ttest_allowed_for_two_numerical():
    assert validate_compatibility("paired_ttest", ["numerical", "numerical"]).allowed is True


def test_paired_ttest_rejected_for_one_categorical():
    result = validate_compatibility("paired_ttest", ["numerical", "categorical"])
    assert result.allowed is False


def test_one_way_anova_allowed_for_numerical_and_categorical():
    assert validate_compatibility("one_way_anova", ["numerical", "categorical"]).allowed is True
    assert validate_compatibility("one_way_anova", ["categorical", "numerical"]).allowed is True


def test_one_way_anova_rejected_for_two_numerical():
    result = validate_compatibility("one_way_anova", ["numerical", "numerical"])
    assert result.allowed is False


def test_simple_linear_regression_allowed_for_two_numerical():
    assert validate_compatibility("simple_linear_regression", ["numerical", "numerical"]).allowed is True


def test_simple_linear_regression_rejected_for_categorical():
    result = validate_compatibility("simple_linear_regression", ["numerical", "categorical"])
    assert result.allowed is False


def test_evaluate_all_includes_new_inferential_types():
    results = evaluate_all_analyses(["numerical", "categorical"])
    names = {r.analysis_type for r in results}
    assert "independent_ttest" in names
    assert "one_way_anova" in names


def test_evaluate_all_includes_regression_for_two_numerical():
    results = evaluate_all_analyses(["numerical", "numerical"])
    names = {r.analysis_type for r in results if r.allowed}
    assert "simple_linear_regression" in names
    assert "paired_ttest" in names
