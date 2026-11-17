"""Durable report content and deny direct Data API access to internal tables."""
from alembic import op
import sqlalchemy as sa

revision = "0002_report_storage_security"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

TABLES = ("users", "datasets", "dataset_columns", "dataset_rows", "analysis_results", "reports")


def upgrade():
    op.add_column("reports", sa.Column("content", sa.LargeBinary(), nullable=True))
    # FastAPI's trusted database role owns the tables (or has BYPASSRLS).
    # No browser/Data API policy is needed: all app data goes through FastAPI.
    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public."{table}" FROM PUBLIC')
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public."{table}" FROM {role}';
                END IF;
            END $$""")


def downgrade():
    # Never silently reopen Data API access during a storage rollback.
    op.drop_column("reports", "content")
