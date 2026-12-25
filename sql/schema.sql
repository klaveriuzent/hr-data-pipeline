CREATE TABLE IF NOT EXISTS departments (
    code text PRIMARY KEY,
    name text NOT NULL
);

INSERT INTO departments (code, name) VALUES
    ('FIN', 'Finance'),
    ('HR', 'Human Resources'),
    ('IT', 'Information Technology'),
    ('OPS', 'Operations'),
    ('SAL', 'Sales')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'succeeded', 'failed')),
    summary jsonb,
    error text
);

-- The database repeats the most important rules, in case data ever arrives another way.
CREATE TABLE IF NOT EXISTS employees (
    employee_no text PRIMARY KEY,
    full_name text NOT NULL,
    email text NOT NULL,
    department_code text NOT NULL REFERENCES departments (code),
    hire_date date NOT NULL,
    termination_date date CHECK (termination_date >= hire_date),
    monthly_salary bigint NOT NULL CHECK (monthly_salary > 0),
    source text NOT NULL,
    source_changed_on date NOT NULL,
    updated_by_run bigint NOT NULL REFERENCES pipeline_runs (id)
);

CREATE INDEX IF NOT EXISTS employees_department_idx ON employees (department_code);

-- Quarantine: records that failed validation, kept with the reasons and the original data.
CREATE TABLE IF NOT EXISTS rejected_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES pipeline_runs (id),
    source text NOT NULL,
    reference text NOT NULL,
    reasons text[] NOT NULL,
    payload jsonb NOT NULL
);

CREATE INDEX IF NOT EXISTS rejected_records_run_idx ON rejected_records (run_id);
