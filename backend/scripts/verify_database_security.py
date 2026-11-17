"""Read-only metadata checks for the configured StatiFy database."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text
from app.db.session import engine
from app.config import get_settings
from sqlalchemy.engine import make_url
from urllib.parse import urlparse


def main():
    settings=get_settings()
    project=urlparse(str(settings.supabase_url)).hostname.split('.')[0]
    url=make_url(settings.database_url)
    if url.username and '.' in url.username:
        assert url.username.rsplit('.',1)[1] == project, 'Database and Auth project identifiers do not match'
    with engine.connect() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        version=db.scalar(text("SELECT version_num FROM alembic_version"))
        rows=db.execute(text("""
          SELECT c.relname, c.relrowsecurity,
            pg_has_role(current_user,c.relowner,'USAGE') AS backend_is_owner,
            has_table_privilege('anon',c.oid,'SELECT') OR has_table_privilege('anon',c.oid,'INSERT') OR has_table_privilege('anon',c.oid,'UPDATE') OR has_table_privilege('anon',c.oid,'DELETE') AS anon_access,
            has_table_privilege('authenticated',c.oid,'SELECT') OR has_table_privilege('authenticated',c.oid,'INSERT') OR has_table_privilege('authenticated',c.oid,'UPDATE') OR has_table_privilege('authenticated',c.oid,'DELETE') AS authenticated_access
          FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='public' AND c.relname IN ('users','datasets','dataset_columns','dataset_rows','analysis_results','reports') ORDER BY c.relname
        """)).all()
        bypass=db.scalar(text("SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname=current_user"))
        print({'project':project,'migration':version,'backend_bypasses_rls':bypass})
        for row in rows:print(dict(row._mapping))
        db.rollback()
    engine.dispose()


if __name__=='__main__':main()
