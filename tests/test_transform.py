from datetime import date

import pytest

from pipeline.models import Employee, RawRecord, Rejection
from pipeline.transform import parse_date, parse_salary, to_employee, transform

TODAY = date(2026, 12, 1)


def api(**changes) -> RawRecord:
    payload = {
        "employeeNo": "E00001",
        "fullName": "Adi  Darma ",
        "email": "Adi@Example.com",
        "department": "finance ",
        "hireDate": "12 Mar 2020",
        "terminationDate": None,
        "monthlySalary": 9_000_000,
        "modifiedOn": "2026-05-01",
    }
    return RawRecord("api", "page 1, item 1", payload | changes)


def branch(**changes) -> RawRecord:
    payload = {
        "NIK": "E00001",
        "Nama": "Adi Darma",
        "Email": "adi@example.com",
        "Departemen": "Finance",
        "Tgl Masuk": "03/04/2020",
        "Tgl Keluar": "",
        "Gaji": "Rp 9.500.000",
        "Tgl Ubah": "02/05/2026",
    }
    return RawRecord("csv", "line 2", payload | changes)


def test_cleans_an_api_record():
    assert to_employee(api(), TODAY) == Employee(
        employee_no="E00001",
        full_name="Adi Darma",
        email="adi@example.com",
        department_code="FIN",
        hire_date=date(2020, 3, 12),
        termination_date=None,
        monthly_salary=9_000_000,
        source="api",
        source_changed_on=date(2026, 5, 1),
    )


def test_csv_dates_are_day_first():
    employee = to_employee(branch(), TODAY)
    assert employee.hire_date == date(2020, 4, 3)
    assert employee.monthly_salary == 9_500_000


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"employeeNo": "1"}, "invalid employee number"),
        ({"fullName": " "}, "missing name"),
        ({"email": None}, "invalid email"),
        ({"department": "Moon Base"}, "unknown department"),
        ({"hireDate": "03/04/2020"}, "invalid hire date"),
        ({"hireDate": "2026-12-02"}, "hire date in the future"),
        ({"terminationDate": "soon"}, "invalid termination date"),
        ({"terminationDate": "2020-03-11"}, "terminated before hired"),
        ({"monthlySalary": 0}, "invalid salary"),
        ({"modifiedOn": ""}, "invalid change date"),
    ],
)
def test_rejects_invalid_records(changes, reason):
    result = to_employee(api(**changes), TODAY)
    assert isinstance(result, Rejection)
    assert result.reasons == [reason]


def test_a_rejection_lists_every_problem():
    result = to_employee(api(fullName="", monthlySalary=-1), TODAY)
    assert result.reasons == ["missing name", "invalid salary"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12500000", 12_500_000),
        ("Rp 12.500.000", 12_500_000),
        ("12.5", None),
        ("-1", None),
        ("tba", None),
        ("", None),
    ],
)
def test_parse_salary(text, expected):
    assert parse_salary(text) == expected


def test_impossible_date_is_not_accepted():
    assert parse_date("31/02/2020", "csv") is None


@pytest.mark.parametrize("newest_first", [True, False])
def test_newest_duplicate_wins_in_any_order(newest_first):
    records = [branch(), api()] if newest_first else [api(), branch()]
    employees, rejections, duplicates = transform(records, TODAY)
    assert [e.source for e in employees] == ["csv"]  # changed one day later than the API copy
    assert (len(rejections), duplicates) == (0, 1)


def test_first_record_wins_when_dates_are_equal():
    employees, _, _ = transform([api(), branch(**{"Tgl Ubah": "01/05/2026"})], TODAY)
    assert employees[0].source == "api"
