import pytest
from fastapi import HTTPException

from app.datasets import service


def _make_dataset(db_session, owner):
    return service.create_dataset_from_table(
        db_session,
        owner,
        name="Survey Results",
        source_type="csv",
        column_names=["gender", "age"],
        rows=[{"gender": "M", "age": 30}, {"gender": "F", "age": 25}],
    )


def test_create_dataset_from_table_sets_counts_and_autodetects_types(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    assert dataset.row_count == 2
    assert dataset.column_count == 2
    types = {c.name: c.variable_type for c in dataset.columns}
    assert types == {"gender": "categorical", "age": "numerical"}


def test_create_dataset_from_table_respects_explicit_column_types(db_session, owner):
    dataset = service.create_dataset_from_table(
        db_session, owner, "Manual", "manual", ["satisfaction"], [{"satisfaction": "High"}], column_types={"satisfaction": "ordinal"}
    )
    assert dataset.columns[0].variable_type == "ordinal"


def test_list_datasets_only_returns_owners_datasets(db_session, owner):
    _make_dataset(db_session, owner)
    from app.models import User

    other = User(supabase_user_id="someone-else")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    service.create_dataset_from_table(db_session, other, "Other", "manual", ["x"], [{"x": 1}])

    assert [d.name for d in service.list_datasets(db_session, owner)] == ["Survey Results"]


def test_get_dataset_preview_paginates_rows_in_order(db_session, owner):
    dataset = service.create_dataset_from_table(db_session, owner, "d", "manual", ["n"], [{"n": i} for i in range(5)])
    total, rows = service.get_dataset_preview(db_session, dataset, limit=2, offset=2)
    assert total == 5
    assert [r.row_number for r in rows] == [3, 4]


def test_get_dataset_summary_reports_missing_and_invalid_values(db_session, owner):
    dataset = service.create_dataset_from_table(db_session, owner, "d", "manual", ["age"], [{"age": 30}, {"age": None}], column_types={"age": "numerical"})
    summary = service.get_dataset_summary(db_session, dataset)
    assert summary.has_missing_values is True
    assert summary.columns[0].missing_count == 1


def test_rename_dataset_updates_name(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    renamed = service.rename_dataset(db_session, dataset, "New Name")
    assert renamed.name == "New Name"


def test_add_column_backfills_existing_rows_with_null(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    service.add_column(db_session, dataset, "notes", "categorical")
    _, rows = service.get_dataset_preview(db_session, dataset, limit=10, offset=0)
    assert all(row.values["notes"] is None for row in rows)
    assert dataset.column_count == 3


def test_add_column_rejects_duplicate_name(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException):
        service.add_column(db_session, dataset, "gender", None)


def test_update_column_rename_updates_row_value_keys(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    column = next(c for c in dataset.columns if c.name == "gender")
    service.update_column(db_session, dataset, column, "sex", None)
    _, rows = service.get_dataset_preview(db_session, dataset, limit=10, offset=0)
    assert all("sex" in row.values and "gender" not in row.values for row in rows)


def test_remove_column_strips_values_and_recomputes_positions(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    gender_column = next(c for c in dataset.columns if c.name == "gender")
    service.remove_column(db_session, dataset, gender_column)
    assert dataset.column_count == 1
    _, rows = service.get_dataset_preview(db_session, dataset, limit=10, offset=0)
    assert all("gender" not in row.values for row in rows)
    remaining = service.get_dataset_with_columns(db_session, dataset)
    assert [c.position for c in remaining.columns] == [0]


def test_add_row_assigns_next_row_number_and_fills_missing_columns(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    row = service.add_row(db_session, dataset, {"gender": "F"})
    assert row.row_number == 3
    assert row.values == {"gender": "F", "age": None}
    assert dataset.row_count == 3


def test_add_row_rejects_unknown_column(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    with pytest.raises(HTTPException):
        service.add_row(db_session, dataset, {"unknown": 1})


def test_update_row_merges_values(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    _, rows = service.get_dataset_preview(db_session, dataset, limit=1, offset=0)
    updated = service.update_row(db_session, dataset, rows[0], {"age": 31})
    assert updated.values["age"] == 31
    assert updated.values["gender"] == "M"


def test_remove_row_decrements_row_count(db_session, owner):
    dataset = _make_dataset(db_session, owner)
    _, rows = service.get_dataset_preview(db_session, dataset, limit=1, offset=0)
    service.remove_row(db_session, dataset, rows[0])
    assert dataset.row_count == 1
