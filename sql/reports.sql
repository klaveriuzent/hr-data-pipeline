-- The last five runs
SELECT id, status, finished_at - started_at AS duration,
       summary ->> 'extracted' AS extracted, summary ->> 'valid' AS valid,
       summary ->> 'rejected' AS rejected, summary ->> 'duplicates' AS duplicates
FROM pipeline_runs
ORDER BY id DESC
LIMIT 5;

-- Why records were rejected in the latest successful run
SELECT reason, count(*) AS records
FROM rejected_records, unnest(reasons) AS reason
WHERE run_id = (SELECT max(id) FROM pipeline_runs WHERE status = 'succeeded')
GROUP BY reason
ORDER BY records DESC, reason;

-- Active employees and salary cost per department
SELECT d.name AS department, count(e.employee_no) AS employees,
       coalesce(sum(e.monthly_salary), 0) AS monthly_salary_cost
FROM departments d
LEFT JOIN employees e
       ON e.department_code = d.code
      AND (e.termination_date IS NULL OR e.termination_date >= current_date)
GROUP BY d.name
ORDER BY employees DESC, department;
