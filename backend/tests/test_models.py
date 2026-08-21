from sqlalchemy import JSON
from sqlalchemy.dialects import postgresql

from app.db.base import Base
from app.models import AnalysisResult, Dataset, DatasetColumn, DatasetRow, Report, User


def test_initial_models_and_relationships_are_registered():
    assert {User.__tablename__, Dataset.__tablename__, DatasetColumn.__tablename__, DatasetRow.__tablename__, AnalysisResult.__tablename__, Report.__tablename__} <= set(Base.metadata.tables)
    assert Dataset.owner.property.mapper.class_ is User
    assert DatasetRow.dataset.property.mapper.class_ is Dataset
    # "values" collides with ColumnCollection.values(), so use bracket access to reach the Column.
    values_column = DatasetRow.__table__.c["values"]
    # JSON on generic dialects, native JSONB on PostgreSQL (matches the Alembic migration).
    assert isinstance(values_column.type, JSON)
    assert isinstance(values_column.type.dialect_impl(postgresql.dialect()), postgresql.JSONB)

