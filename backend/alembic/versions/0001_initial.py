"""initial foundation schema"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    jsonb = postgresql.JSONB()
    op.create_table("users", sa.Column("id", uuid, primary_key=True), sa.Column("supabase_user_id", sa.String(255), nullable=False), sa.Column("email", sa.String(320)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.UniqueConstraint("supabase_user_id"))
    op.create_index("ix_users_supabase_user_id", "users", ["supabase_user_id"])
    op.create_table("datasets", sa.Column("id", uuid, primary_key=True), sa.Column("owner_id", uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("source_type", sa.String(32), nullable=False), sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"), sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_datasets_owner_id", "datasets", ["owner_id"])
    op.create_index("ix_datasets_owner_created_at", "datasets", ["owner_id", "created_at"])
    op.create_table("dataset_columns", sa.Column("id", uuid, primary_key=True), sa.Column("dataset_id", uuid, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("position", sa.Integer(), nullable=False), sa.Column("variable_type", sa.String(32)), sa.UniqueConstraint("dataset_id", "name", name="uq_dataset_columns_dataset_name"))
    op.create_index("ix_dataset_columns_dataset_id", "dataset_columns", ["dataset_id"])
    op.create_table("dataset_rows", sa.Column("id", uuid, primary_key=True), sa.Column("dataset_id", uuid, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False), sa.Column("row_number", sa.Integer(), nullable=False), sa.Column("values", jsonb, nullable=False), sa.UniqueConstraint("dataset_id", "row_number", name="uq_dataset_rows_dataset_row_number"))
    op.create_index("ix_dataset_rows_dataset_id", "dataset_rows", ["dataset_id"])
    op.create_table("analysis_results", sa.Column("id", uuid, primary_key=True), sa.Column("dataset_id", uuid, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False), sa.Column("analysis_type", sa.String(64), nullable=False), sa.Column("result_payload", jsonb, nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_analysis_results_dataset_id", "analysis_results", ["dataset_id"])
    op.create_index("ix_analysis_results_dataset_created_at", "analysis_results", ["dataset_id", "created_at"])
    op.create_table("reports", sa.Column("id", uuid, primary_key=True), sa.Column("dataset_id", uuid, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("storage_path", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_reports_dataset_id", "reports", ["dataset_id"])
    op.create_index("ix_reports_dataset_created_at", "reports", ["dataset_id", "created_at"])


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_table("analysis_results")
    op.drop_table("dataset_rows")
    op.drop_table("dataset_columns")
    op.drop_table("datasets")
    op.drop_table("users")

