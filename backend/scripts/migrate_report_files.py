"""Copy legacy PDFs into durable database storage after alembic upgrade head.

Defaults to a read-only inventory. --copy writes bytea while retaining originals.
--remove-originals removes only files already verified against their stored bytea.
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models import Report
from app.reports.service import resolve_report_path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--copy",action="store_true")
    parser.add_argument("--remove-originals",action="store_true")
    args=parser.parse_args()
    copied=missing=verified=0
    with SessionLocal() as db:
        for report in db.scalars(select(Report).where(Report.storage_path.is_not(None))):
            path=resolve_report_path(report.storage_path)
            if not path.exists():
                missing+=1;continue
            content=path.read_bytes()
            if args.copy and report.content is None:
                report.content=content;db.commit();db.expire(report,["content"]);copied+=1
            if report.content == content:
                verified+=1
                if args.remove_originals:
                    path.unlink();report.storage_path=None;db.commit()
        print({"copied":copied,"verified":verified,"missing_files":missing})


if __name__=="__main__":main()
