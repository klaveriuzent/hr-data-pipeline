from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class RawRecord:
    """One record exactly as the source gave it."""

    source: str  # "api" or "csv"
    reference: str  # where to find it in the source, e.g. "page 2, item 5"
    payload: dict


@dataclass(frozen=True)
class Employee:
    employee_no: str
    full_name: str
    email: str
    department_code: str
    hire_date: date
    termination_date: date | None
    monthly_salary: int
    source: str
    source_changed_on: date


@dataclass(frozen=True)
class Rejection:
    record: RawRecord
    reasons: list[str]


@dataclass
class Summary:
    """The numbers of one run. Reconciliation checks that they add up."""

    extracted: int = 0
    valid: int = 0
    rejected: int = 0
    duplicates: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    salary_total: int = 0
    reasons: dict[str, int] = field(default_factory=dict)
