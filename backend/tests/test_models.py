from app.db.base import Base
from app.models import AnalysisResult, Dataset, DatasetColumn, DatasetRow, Report, User


def test_initial_models_and_relationships_are_registered():
    assert {User.__tablename__, Dataset.__tablename__, DatasetColumn.__tablename__, DatasetRow.__tablename__, AnalysisResult.__tablename__, Report.__tablename__} <= set(Base.metadata.tables)
    assert Dataset.owner.property.mapper.class_ is User
    assert DatasetRow.dataset.property.mapper.class_ is Dataset
    assert DatasetRow.__table__.c.values.type.__class__.__name__ == "JSONB"

