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
