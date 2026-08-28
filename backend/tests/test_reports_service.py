from pathlib import Path

import pytest
from fastapi import HTTPException

from app.analysis import service as analysis_service
from app.datasets import service as dataset_service
from app.reports import service as report_service


def _make_dataset_with_analysis(db_session, owner):
    rows = [{"gender": "A", "response": "Yes"}] * 10 + [{"gender": "A", "response": "No"}] * 20 + [{"gender": "B", "response": "Yes"}] * 20 + [{"gender": "B", "response": "No"}] * 10
    dataset = dataset_service.create_dataset_from_table(
        db_session, owner, "Survey", "manual", ["gender", "response", "age"], [{**r, "age": 25} for r in rows], column_types={"gender": "categorical", "response": "categorical", "age": "numerical"}
    )
    analysis_service.run_chi_square(db_session, dataset, "gender", "response")
    return dataset


def test_generate_report_creates_file_and_db_record(db_session, owner, tmp_path):
    dataset = _make_dataset_with_analysis(db_session, owner)
    report = report_service.generate_report(db_session, dataset, tmp_path)

    assert report.dataset_id == dataset.id
    assert report.name == "Survey report"
    assert Path(report.storage_path).exists()
    assert Path(report.storage_path).read_bytes().startswith(b"%PDF")


def test_generate_report_uses_custom_name(db_session, owner, tmp_path):
    dataset = _make_dataset_with_analysis(db_session, owner)
    report = report_service.generate_report(db_session, dataset, tmp_path, name="Midterm Report")
    assert report.name == "Midterm Report"


def test_generate_report_with_no_analysis_results_still_works(db_session, owner, tmp_path):
    dataset = dataset_service.create_dataset_from_table(db_session, owner, "Bare", "manual", ["x"], [{"x": 1}, {"x": 2}], column_types={"x": "numerical"})
    report = report_service.generate_report(db_session, dataset, tmp_path)
    assert Path(report.storage_path).exists()


def test_generate_report_filters_to_specific_analysis_ids(db_session, owner, tmp_path):
    dataset = _make_dataset_with_analysis(db_session, owner)
    all_results = analysis_service.list_analysis_results(db_session, dataset)
    report = report_service.generate_report(db_session, dataset, tmp_path, analysis_result_ids=[all_results[0].id])
    assert Path(report.storage_path).exists()


def test_list_reports_returns_only_this_datasets_reports(db_session, owner, tmp_path):
    dataset_a = _make_dataset_with_analysis(db_session, owner)
    dataset_b = dataset_service.create_dataset_from_table(db_session, owner, "Other", "manual", ["x"], [{"x": 1}])
    report_service.generate_report(db_session, dataset_a, tmp_path)
    report_service.generate_report(db_session, dataset_b, tmp_path)

    reports_a = report_service.list_reports(db_session, dataset_a)
    assert len(reports_a) == 1
    assert reports_a[0].dataset_id == dataset_a.id


def test_get_report_requires_dataset_match(db_session, owner, tmp_path):
    dataset_a = _make_dataset_with_analysis(db_session, owner)
    dataset_b = dataset_service.create_dataset_from_table(db_session, owner, "Other", "manual", ["x"], [{"x": 1}])
    report = report_service.generate_report(db_session, dataset_a, tmp_path)

    with pytest.raises(HTTPException) as exc_info:
        report_service.get_report(db_session, dataset_b, report.id)
    assert exc_info.value.status_code == 404


def test_delete_report_removes_file_and_db_record(db_session, owner, tmp_path):
    dataset = _make_dataset_with_analysis(db_session, owner)
    report = report_service.generate_report(db_session, dataset, tmp_path)
    file_path = Path(report.storage_path)
    assert file_path.exists()

    report_service.delete_report(db_session, dataset, report)
    assert not file_path.exists()
    assert report_service.list_reports(db_session, dataset) == []


def test_get_report_file_path_raises_if_file_missing(db_session, owner, tmp_path):
    dataset = _make_dataset_with_analysis(db_session, owner)
    report = report_service.generate_report(db_session, dataset, tmp_path)
    Path(report.storage_path).unlink()

    with pytest.raises(HTTPException) as exc_info:
        report_service.get_report_file_path(report)
    assert exc_info.value.status_code == 404
