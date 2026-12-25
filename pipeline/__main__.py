"""Command line entry point: python -m pipeline"""

import logging
import os
import sys
from datetime import date
from pathlib import Path

import httpx
import psycopg

from pipeline.extract import extract_api, extract_csv
from pipeline.models import RawRecord, Summary
from pipeline.run import run_pipeline


def report(summary: Summary) -> str:
    lines = [
        "Reconciliation: OK",
        f"  Extracted    {summary.extracted:>5}",
        f"  = Valid      {summary.valid:>5}  (inserted {summary.inserted},"
        f" updated {summary.updated}, unchanged {summary.unchanged})",
        f"  + Rejected   {summary.rejected:>5}",
        f"  + Duplicates {summary.duplicates:>5}",
        "Rejection reasons (one record can have several):",
    ]
    ordered = sorted(summary.reasons.items(), key=lambda item: (-item[1], item[0]))
    return "\n".join(lines + [f"  {count:>3}  {reason}" for reason, count in ordered])


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        database_url = os.environ["DATABASE_URL"]
        api_url = os.environ["SOURCE_API_URL"]
        csv_path = Path(os.environ["SOURCE_CSV"])
    except KeyError as missing:
        print(f"Missing environment variable: {missing}", file=sys.stderr)
        return 2

    with (
        httpx.Client(base_url=api_url, timeout=10) as client,
        psycopg.connect(database_url, autocommit=True) as conn,
    ):

        def extract() -> list[RawRecord]:
            return extract_api(client) + extract_csv(csv_path)

        try:
            summary = run_pipeline(conn, extract, today=date.today())
        except Exception as error:
            logging.error("Run failed, no employee data was changed. %s", error)
            return 1
    print(report(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
