# hr-data-pipeline

An ETL pipeline that moves employee records from an old HR system to PostgreSQL. It reads a paginated API and a CSV file, cleans and validates each record, and checks that nothing was lost along the way.

This is a portfolio project. **All data is synthetic**, and the old HR system is a small mock API in this repository.

```mermaid
flowchart LR
    api[HR API<br/>JSON, paginated] --> extract
    csv[Branch file<br/>CSV] --> extract
    extract --> transform[clean, map<br/>and validate]
    transform -->|valid| employees[(employees)]
    transform -->|invalid, with reasons| rejected[(rejected_records)]
    employees --> reconcile
    rejected --> reconcile[reconcile<br/>counts and salary total]
```

## Run it

You need Docker with Compose.

```bash
docker compose run --rm --build pipeline
```

This starts PostgreSQL and the mock API, then runs the pipeline:

```
WARNING pipeline.extract: /employees {'page': 2, 'page_size': 50}: HTTP 503, retrying in 0.5s
Reconciliation: OK
  Extracted      273
  = Valid        250  (inserted 250, updated 0, unchanged 0)
  + Rejected      14
  + Duplicates     9
Rejection reasons (one record can have several):
    4  unknown department
    3  invalid salary
    2  invalid email
    2  missing name
    1  hire date in the future
    1  invalid employee number
    1  invalid hire date
    1  terminated before hired
```

The mock API fails once on page 2 on purpose, to show the retry. Run the same command again and all 250 employees are reported as `unchanged`.

See the results with the queries in [`sql/reports.sql`](sql/reports.sql):

```bash
docker compose exec -T db psql -U demo hr < sql/reports.sql
```

Stop everything and delete the demo data:

```bash
docker compose down -v
```

## How it works

| Step | File | What it does |
| --- | --- | --- |
| Extract | [`extract.py`](pipeline/extract.py) | Reads every API page and the CSV file. Retries temporary errors and stops if the API returns fewer records than it reported. |
| Transform | [`transform.py`](pipeline/transform.py) | Maps both sources to one format, validates each record, and keeps the newest copy of each employee. |
| Load | [`load.py`](pipeline/load.py) | Inserts new employees, updates changed ones, and skips the rest. Stores rejected records with their reasons and original data. |
| Reconcile | [`reconcile.py`](pipeline/reconcile.py) | Checks that extracted = valid + rejected + duplicates, and that the row count and salary total in the table match. |

[`run.py`](pipeline/run.py) connects the steps and records every run in `pipeline_runs`.

## Design decisions

- **Rejected records are kept, not dropped.** Someone can fix them at the source, because the reasons and the original data are in `rejected_records`.
- **Loading is all or nothing.** Load and reconciliation share one transaction. If a check fails, the employee table stays as it was and the run is marked `failed`.
- **Running it twice is safe.** The employee number is the key, so a second run never creates duplicates.
- **Date formats are set per source.** The CSV file is day first. Guessing could read `03/04/2020` as the wrong month.
- **Validation comes before removing duplicates.** If the newest copy of an employee is invalid, the newest valid copy is loaded and the invalid one is reported.

## Limitations

- Every run reads the full source. There is no incremental load.
- Employees deleted at the source are not deleted in PostgreSQL.
- Rows are written one at a time, which is fine for thousands of records. For millions, load a staging table with `COPY` first.
- Salaries and emails are stored as plain text. Real HR data would need access control and masking.

## Tests

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
docker compose up -d --wait db
TEST_DATABASE_URL=postgresql://demo:demo@localhost:5433/hr pytest
```

The tests cover retries, validation rules, duplicates, repeated runs, and rollback. The database tests use a real PostgreSQL in a temporary schema, and are skipped when `TEST_DATABASE_URL` is not set.

## Built with

Python 3.12, PostgreSQL 16, psycopg 3, HTTPX, FastAPI (mock API), pytest, Docker Compose, and GitHub Actions.

## License

[MIT](LICENSE)
