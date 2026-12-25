"""End-to-end tests with the synthetic API, the CSV file and a real PostgreSQL."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pipeline import run as run_module
from pipeline.extract import ExtractError, extract_api, extract_csv
from pipeline.reconcile import ReconciliationError
from pipeline.run import run_pipeline
from source_api.generate import CSV_PATH, csv_records
from source_api.main import create_app

TODAY = date(2026, 12, 1)
REPORTS = Path(__file__).parent.parent / "sql" / "reports.sql"


@pytest.fixture(scope="module")
def records():
    client = TestClient(create_app(fail_once_on_page=2))
    return extract_api(client, sleep=lambda seconds: None) + extract_csv(CSV_PATH)


def count(conn, table: str) -> int:
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_csv_file_matches_the_generator():
    assert [r.payload for r in extract_csv(CSV_PATH)] == csv_records()


def test_first_run_accounts_for_every_record(conn, records):
    summary = run_pipeline(conn, lambda: records, TODAY)
    assert (summary.extracted, summary.valid, summary.rejected, summary.duplicates) == (
        273,
        250,
        14,
        9,
    )
    assert summary.inserted == count(conn, "employees") == 250
    assert count(conn, "rejected_records") == 14


def test_second_run_changes_nothing(conn, records):
    run_pipeline(conn, lambda: records, TODAY)
    summary = run_pipeline(conn, lambda: records, TODAY)
    assert (summary.inserted, summary.updated, summary.unchanged) == (0, 0, 250)
    assert count(conn, "employees") == 250


def test_a_changed_record_is_updated(conn, records):
    run_pipeline(conn, lambda: records, TODAY)
    target = next(r for r in records if r.payload.get("NIK") == "E00201")
    changed = type(target)(target.source, target.reference, target.payload | {"Gaji": "1.000.000"})
    summary = run_pipeline(conn, lambda: [changed if r is target else r for r in records], TODAY)
    assert (summary.inserted, summary.updated, summary.unchanged) == (0, 1, 249)
    salary = "SELECT monthly_salary FROM employees WHERE employee_no = 'E00201'"
    assert conn.execute(salary).fetchone()[0] == 1_000_000


def test_failed_reconciliation_rolls_back_and_is_recorded(conn, records, monkeypatch):
    def lose_one(conn, run_id, employees, summary):
        load(conn, run_id, employees[1:], summary)

    load = run_module.load_employees
    monkeypatch.setattr(run_module, "load_employees", lose_one)
    with pytest.raises(ReconciliationError, match="expected 250 employees in the table, found 249"):
        run_pipeline(conn, lambda: records, TODAY)
    assert count(conn, "employees") == count(conn, "rejected_records") == 0
    assert conn.execute("SELECT status FROM pipeline_runs").fetchall() == [("failed",)]


def test_failed_extract_is_recorded(conn):
    def broken():
        raise ExtractError("source is down")

    with pytest.raises(ExtractError):
        run_pipeline(conn, broken, TODAY)
    assert conn.execute("SELECT status, error FROM pipeline_runs").fetchone() == (
        "failed",
        "ExtractError: source is down",
    )


def test_report_queries_run(conn, records):
    run_pipeline(conn, lambda: records, TODAY)
    statements = [s for s in REPORTS.read_text(encoding="utf-8").split(";") if s.strip()]
    results = [conn.execute(statement).fetchall() for statement in statements]
    assert len(results) == 3
    assert sum(row[1] for row in results[2]) == 250
