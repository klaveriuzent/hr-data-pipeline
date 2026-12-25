"""Step 4: write employees and rejections to PostgreSQL."""

from dataclasses import asdict

import psycopg
from psycopg.types.json import Jsonb

from pipeline.models import Employee, Rejection, Summary

# Running the pipeline again is safe: known employees are updated, never added twice.
# The WHERE clause skips rows that are already the same, so they return nothing.
# "xmax = 0" is true only for a newly inserted row.
UPSERT = """
INSERT INTO employees AS e (
    employee_no, full_name, email, department_code, hire_date, termination_date,
    monthly_salary, source, source_changed_on, updated_by_run
) VALUES (
    %(employee_no)s, %(full_name)s, %(email)s, %(department_code)s, %(hire_date)s,
    %(termination_date)s, %(monthly_salary)s, %(source)s, %(source_changed_on)s, %(run_id)s
)
ON CONFLICT (employee_no) DO UPDATE SET
    full_name = excluded.full_name,
    email = excluded.email,
    department_code = excluded.department_code,
    hire_date = excluded.hire_date,
    termination_date = excluded.termination_date,
    monthly_salary = excluded.monthly_salary,
    source = excluded.source,
    source_changed_on = excluded.source_changed_on,
    updated_by_run = excluded.updated_by_run
WHERE (e.full_name, e.email, e.department_code, e.hire_date, e.termination_date,
       e.monthly_salary, e.source, e.source_changed_on)
      IS DISTINCT FROM
      (excluded.full_name, excluded.email, excluded.department_code, excluded.hire_date,
       excluded.termination_date, excluded.monthly_salary, excluded.source,
       excluded.source_changed_on)
RETURNING xmax = 0 AS inserted
"""


def load_employees(
    conn: psycopg.Connection, run_id: int, employees: list[Employee], summary: Summary
) -> None:
    for employee in employees:
        row = conn.execute(UPSERT, asdict(employee) | {"run_id": run_id}).fetchone()
        if row is None:
            summary.unchanged += 1
        elif row[0]:
            summary.inserted += 1
        else:
            summary.updated += 1


def load_rejections(conn: psycopg.Connection, run_id: int, rejections: list[Rejection]) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO rejected_records (run_id, source, reference, reasons, payload)"
            " VALUES (%s, %s, %s, %s, %s)",
            [
                (run_id, r.record.source, r.record.reference, r.reasons, Jsonb(r.record.payload))
                for r in rejections
            ],
        )
