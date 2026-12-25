"""Step 5: prove that no record was lost between the sources and the database."""

import psycopg

from pipeline.models import Employee, Summary


class ReconciliationError(Exception):
    pass


def reconcile(conn: psycopg.Connection, employees: list[Employee], summary: Summary) -> None:
    accounted = summary.valid + summary.rejected + summary.duplicates
    if summary.extracted != accounted:
        raise ReconciliationError(f"extracted {summary.extracted}, accounted for {accounted}")

    # Compare what we meant to load with what the table really holds.
    count, salary_total = conn.execute(
        "SELECT count(*), coalesce(sum(monthly_salary), 0) FROM employees"
        " WHERE employee_no = ANY(%s)",
        [[e.employee_no for e in employees]],
    ).fetchone()
    if count != summary.valid:
        raise ReconciliationError(f"expected {summary.valid} employees in the table, found {count}")
    if salary_total != summary.salary_total:
        raise ReconciliationError(
            f"expected a salary total of {summary.salary_total}, found {salary_total}"
        )
