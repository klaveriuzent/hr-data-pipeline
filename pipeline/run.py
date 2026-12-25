"""Runs the steps in order and records the result of each run."""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from pipeline.load import load_employees, load_rejections
from pipeline.models import RawRecord, Summary
from pipeline.reconcile import reconcile
from pipeline.transform import transform

SCHEMA = Path(__file__).parent.parent / "sql" / "schema.sql"


def run_pipeline(
    conn: psycopg.Connection, extract: Callable[[], list[RawRecord]], today: date
) -> Summary:
    """`conn` must be in autocommit mode, so that a failed run is still recorded."""
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    run_id = conn.execute("INSERT INTO pipeline_runs DEFAULT VALUES RETURNING id").fetchone()[0]
    try:
        records = extract()
        employees, rejections, duplicates = transform(records, today)
        summary = Summary(
            extracted=len(records),
            valid=len(employees),
            rejected=len(rejections),
            duplicates=duplicates,
            salary_total=sum(e.monthly_salary for e in employees),
            reasons=dict(Counter(reason for r in rejections for reason in r.reasons)),
        )
        # All or nothing: if loading or reconciliation fails, the tables stay as they were.
        with conn.transaction():
            load_employees(conn, run_id, employees, summary)
            load_rejections(conn, run_id, rejections)
            reconcile(conn, employees, summary)
            conn.execute(
                "UPDATE pipeline_runs SET status = 'succeeded', finished_at = clock_timestamp(),"
                " summary = %s WHERE id = %s",
                [Jsonb(asdict(summary)), run_id],
            )
        return summary
    except Exception as error:
        conn.execute(
            "UPDATE pipeline_runs SET status = 'failed', finished_at = clock_timestamp(),"
            " error = %s WHERE id = %s",
            [f"{type(error).__name__}: {error}", run_id],
        )
        raise
