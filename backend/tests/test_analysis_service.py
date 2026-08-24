import pytest
from fastapi import HTTPException

from app.analysis import service
from app.datasets import service as dataset_service


def _make_dataset(db_session, owner):
    rows = [{"gender": "A", "response": "Yes"}] * 10 + [{"gender": "A", "response": "No"}] * 20 + [{"gender": "B", "response": "Yes"}] * 20 + [{"gender": "B", "response": "No"}] * 10
    return dataset_service.create_dataset_from_table(
        db_session, owner, "Survey", "manual", ["gender", "response", "age"], [{**r, "age": 25} for r in rows], column_types={"gender": "categorical", "response": "categorical", "age": "numerical"}
    )


def test_recommend_analyses_for_two_categorical_variables(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    results = service.recommend_analyses(db_session, dataset, ["gender", "response"])
    allowed = {r.analysis_type for r in results if r.allowed}
    assert "cross_tabulation" in allowed
    assert "chi_square_test_of_independence" in allowed
    assert "mean" not in allowed


def test_recommend_analyses_rejects_unknown_column(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException):
        service.recommend_analyses(db_session, dataset, ["nonexistent"])


def test_validate_analysis_matches_registry_result(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    result = service.validate_analysis(db_session, dataset, "mean", ["gender"])
    assert result.allowed is False
    assert "not appropriate" in result.reason


def test_run_cross_tabulation_produces_expected_table(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    table = service.run_cross_tabulation(db_session, dataset, "gender", "response")
    assert table.row_labels == ["A", "B"]
    assert table.grand_total == 60


def test_run_cross_tabulation_rejects_incompatible_types(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException) as exc_info:
        service.run_cross_tabulation(db_session, dataset, "gender", "age")
    assert exc_info.value.status_code == 422


def test_run_cross_tabulation_rejects_same_column_twice(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException) as exc_info:
        service.run_cross_tabulation(db_session, dataset, "gender", "gender")
    assert exc_info.value.status_code == 400


def test_run_chi_square_persists_analysis_result(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    result, analysis_result = service.run_chi_square(db_session, dataset, "gender", "response")
    assert result.significant is True
    assert analysis_result.analysis_type == "chi_square_test_of_independence"
    assert analysis_result.result_payload["chi_square"]["p_value"] == pytest.approx(result.p_value)

    stored = service.list_analysis_results(db_session, dataset)
    assert len(stored) == 1
    assert stored[0].id == analysis_result.id


def test_run_chi_square_rejects_when_conditions_not_met(db_session, owner):
    # Small, lopsided sample -> expected counts will violate Cochran's rule
    rows = [{"a": "x", "b": "p"}] * 1 + [{"a": "x", "b": "q"}] * 1 + [{"a": "y", "b": "p"}] * 1 + [{"a": "y", "b": "q"}] * 20
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Small", "manual", ["a", "b"], rows, column_types={"a": "categorical", "b": "categorical"})
    with pytest.raises(HTTPException) as exc_info:
        service.run_chi_square(db_session, dataset, "a", "b")
    assert exc_info.value.status_code == 422
    assert "not met" in exc_info.value.detail

    # No AnalysisResult should have been persisted for the rejected run
    assert service.list_analysis_results(db_session, dataset) == []


def test_run_chi_square_force_true_runs_anyway(db_session, owner):
    rows = [{"a": "x", "b": "p"}] * 1 + [{"a": "x", "b": "q"}] * 1 + [{"a": "y", "b": "p"}] * 1 + [{"a": "y", "b": "q"}] * 20
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Small", "manual", ["a", "b"], rows, column_types={"a": "categorical", "b": "categorical"})
    result, analysis_result = service.run_chi_square(db_session, dataset, "a", "b", force=True)
    assert result.conditions.met is False
    assert analysis_result.id is not None


def test_get_analysis_result_requires_dataset_match(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    _, analysis_result = service.run_chi_square(db_session, dataset, "gender", "response")

    other_dataset = dataset_service.create_dataset_from_table(db_session, owner, "Other", "manual", ["x"], [{"x": 1}])
    with pytest.raises(HTTPException) as exc_info:
        service.get_analysis_result(db_session, other_dataset, analysis_result.id)
    assert exc_info.value.status_code == 404
