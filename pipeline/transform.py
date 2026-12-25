"""Steps 2 and 3: map both sources to one format, validate, and remove duplicates."""

import re
from collections.abc import Iterable
from datetime import date, datetime

from pipeline.models import Employee, RawRecord, Rejection

# Our field name -> the field name in each source.
FIELDS = {
    "api": {
        "employee_no": "employeeNo",
        "full_name": "fullName",
        "email": "email",
        "department": "department",
        "hire_date": "hireDate",
        "termination_date": "terminationDate",
        "salary": "monthlySalary",
        "changed_on": "modifiedOn",
    },
    "csv": {
        "employee_no": "NIK",
        "full_name": "Nama",
        "email": "Email",
        "department": "Departemen",
        "hire_date": "Tgl Masuk",
        "termination_date": "Tgl Keluar",
        "salary": "Gaji",
        "changed_on": "Tgl Ubah",
    },
}

# Each source has its own list. Guessing would turn 03/04/2020 into the wrong month.
DATE_FORMATS = {"api": ["%Y-%m-%d", "%d %b %Y"], "csv": ["%d/%m/%Y"]}

DEPARTMENT_CODES = {
    "fin": "FIN",
    "finance": "FIN",
    "hr": "HR",
    "human resources": "HR",
    "it": "IT",
    "i.t.": "IT",
    "information technology": "IT",
    "ops": "OPS",
    "operations": "OPS",
    "sal": "SAL",
    "sales": "SAL",
}


def clean(value: object) -> str:
    """Text without extra spaces. None becomes an empty string."""
    return " ".join(str(value).split()) if value is not None else ""


def parse_date(text: str, source: str) -> date | None:
    for date_format in DATE_FORMATS[source]:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


def parse_salary(text: str) -> int | None:
    """Accepts 12500000 and 'Rp 12.500.000'."""
    match = re.fullmatch(r"(?:Rp ?)?(\d+|\d{1,3}(?:\.\d{3})+)", text)
    return int(match[1].replace(".", "")) if match else None


def to_employee(record: RawRecord, today: date) -> Employee | Rejection:
    """Return a clean employee, or a rejection that lists every problem in the record."""
    names = FIELDS[record.source]
    value = {ours: clean(record.payload.get(theirs)) for ours, theirs in names.items()}
    reasons = []

    if not re.fullmatch(r"E\d{5}", value["employee_no"]):
        reasons.append("invalid employee number")
    if not value["full_name"]:
        reasons.append("missing name")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value["email"]):
        reasons.append("invalid email")

    department = DEPARTMENT_CODES.get(value["department"].lower())
    if department is None:
        reasons.append("unknown department")

    hired = parse_date(value["hire_date"], record.source)
    if hired is None:
        reasons.append("invalid hire date")
    elif hired > today:
        reasons.append("hire date in the future")

    left = None
    if value["termination_date"]:
        left = parse_date(value["termination_date"], record.source)
        if left is None:
            reasons.append("invalid termination date")
        elif hired and left < hired:
            reasons.append("terminated before hired")

    salary = parse_salary(value["salary"])
    if not salary:  # not a number, negative, or zero
        reasons.append("invalid salary")

    changed_on = parse_date(value["changed_on"], record.source)
    if changed_on is None:
        reasons.append("invalid change date")

    if reasons:
        return Rejection(record, reasons)
    return Employee(
        employee_no=value["employee_no"],
        full_name=value["full_name"],
        email=value["email"].lower(),
        department_code=department,
        hire_date=hired,
        termination_date=left,
        monthly_salary=salary,
        source=record.source,
        source_changed_on=changed_on,
    )


def transform(
    records: Iterable[RawRecord], today: date
) -> tuple[list[Employee], list[Rejection], int]:
    """Return the employees to load, the rejections, and the number of outdated copies skipped."""
    newest: dict[str, Employee] = {}
    rejections: list[Rejection] = []
    duplicates = 0

    for record in records:
        result = to_employee(record, today)
        if isinstance(result, Rejection):
            rejections.append(result)
            continue
        current = newest.get(result.employee_no)
        if current:
            duplicates += 1
        # The newest version wins. On the same date the first one read (the API) stays.
        if current is None or result.source_changed_on > current.source_changed_on:
            newest[result.employee_no] = result

    return list(newest.values()), rejections, duplicates
