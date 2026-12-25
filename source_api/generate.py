"""Generates the synthetic HR data. Every name, address and salary here is made up.

The same seed always gives the same data, so tests can rely on exact counts.
Run `python -m source_api.generate` to write data/branch_employees.csv again.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

CSV_PATH = Path(__file__).parent.parent / "data" / "branch_employees.csv"

FIRST = ["Adi", "Bella", "Citra", "Dimas", "Eka", "Farah", "Gilang", "Hana", "Indra", "Kirana"]
LAST = ["Aditya", "Basuki", "Cahyono", "Darma", "Effendi", "Gunadi", "Hartono", "Iskandar"]
# The old system let people type the department, so one department has several spellings.
DEPARTMENTS = {
    "FIN": ["FIN", "Finance", "finance "],
    "HR": ["HR", "Human Resources"],
    "IT": ["IT", "I.T.", "Information Technology"],
    "OPS": ["OPS", "Operations"],
    "SAL": ["SAL", "Sales"],
}


def _person(rng: random.Random, number: int) -> dict:
    first, last = rng.choice(FIRST), rng.choice(LAST)
    return {
        "number": f"E{number:05d}",
        "name": f"{first} {last}",
        "email": f"{first}.{last}.{number}@example.com".lower(),
        "department": rng.choice(DEPARTMENTS[rng.choice(list(DEPARTMENTS))]),
        "hired": date(2015, 1, 1) + timedelta(days=rng.randrange(3500)),
        "salary": rng.randrange(50, 300) * 100_000,
        "changed": date(2026, 1, 1) + timedelta(days=rng.randrange(180)),
    }


def api_records() -> list[dict]:
    """Records served by the API: 200 good, 4 outdated copies, 9 with a problem."""
    rng = random.Random(42)

    def row(person: dict, **changes) -> dict:
        # Dates come in two formats, as if two versions of the system had written them.
        style = "%Y-%m-%d" if int(person["number"][1:]) % 3 else "%d %b %Y"
        record = {
            "employeeNo": person["number"],
            "fullName": person["name"],
            "email": person["email"],
            "department": person["department"],
            "hireDate": person["hired"].strftime(style),
            "terminationDate": None,
            "monthlySalary": person["salary"],
            "modifiedOn": person["changed"].isoformat(),
        }
        return record | changes

    people = [_person(rng, number) for number in range(1, 201)]
    records = [row(person) for person in people]
    records += [row(p, monthlySalary=4_000_000, modifiedOn="2025-06-01") for p in people[:4]]

    problems = [
        {"department": "Moon Base"},
        {"department": ""},
        {"department": "XX"},
        {"email": None},
        {"email": "not-an-email"},
        {"hireDate": "2099-01-01"},
        {"hireDate": "2020-05-01", "terminationDate": "2019-05-01"},
        {"monthlySalary": -1},
        {"fullName": "  ", "monthlySalary": 0},  # two problems in one record
    ]
    for number, problem in enumerate(problems, start=901):
        records.append(row(_person(rng, number), **problem))

    rng.shuffle(records)
    return records


def csv_records() -> list[dict]:
    """Records in the branch file: 50 good, 5 outdated copies of API records, 5 with a problem."""
    rng = random.Random(7)

    def row(person: dict, **changes) -> dict:
        record = {
            "NIK": person["number"],
            "Nama": person["name"],
            "Email": person["email"].upper(),
            "Departemen": person["department"],
            "Tgl Masuk": person["hired"].strftime("%d/%m/%Y"),
            "Tgl Keluar": "",
            "Gaji": f"Rp {person['salary']:,}".replace(",", "."),
            "Tgl Ubah": person["changed"].strftime("%d/%m/%Y"),
        }
        return record | changes

    records = [row(_person(rng, number)) for number in range(201, 251)]
    records += [row(_person(rng, n), **{"Tgl Ubah": "15/03/2025"}) for n in range(10, 15)]
    problems = [
        {"Tgl Masuk": "31/02/2020"},
        {"Nama": ""},
        {"Departemen": "Unknown"},
        {"NIK": "12-ABC"},
        {"Gaji": "tba"},
    ]
    for number, problem in enumerate(problems, start=951):
        records.append(row(_person(rng, number), **problem))
    return records


if __name__ == "__main__":
    rows = csv_records()
    CSV_PATH.parent.mkdir(exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {CSV_PATH}")
