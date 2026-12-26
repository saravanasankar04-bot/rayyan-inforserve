-- Metabase BI Analytics SQL Views (PostgreSQL)
-- Safe to run after initial Django migrations in production.

CREATE OR REPLACE VIEW vw_monthly_revenue_expenses AS
SELECT
    DATE_TRUNC('month', issue_date)::date AS month,
    SUM(CASE WHEN doc_type = 'invoice' AND status NOT IN ('cancelled', 'draft') THEN total_amount ELSE 0 END) AS billed_revenue,
    SUM(CASE WHEN doc_type = 'invoice' AND status NOT IN ('cancelled', 'draft') THEN amount_paid ELSE 0 END) AS collected_revenue,
    SUM(CASE WHEN doc_type = 'invoice' AND status NOT IN ('cancelled', 'draft') THEN balance_due ELSE 0 END) AS outstanding_balance
FROM billing_billingdocument
GROUP BY 1
ORDER BY 1 DESC;

CREATE OR REPLACE VIEW vw_customer_ltv AS
SELECT
    c.customer_code,
    c.display_name,
    c.category,
    c.status,
    COUNT(b.id) FILTER (WHERE b.doc_type = 'invoice' AND b.status <> 'cancelled') AS invoice_count,
    COALESCE(SUM(b.total_amount) FILTER (WHERE b.doc_type = 'invoice' AND b.status <> 'cancelled'), 0) AS total_billed,
    COALESCE(SUM(b.amount_paid) FILTER (WHERE b.doc_type = 'invoice' AND b.status <> 'cancelled'), 0) AS total_paid,
    COALESCE(SUM(b.balance_due) FILTER (WHERE b.doc_type = 'invoice' AND b.status <> 'cancelled'), 0) AS total_outstanding
FROM customers_customer c
LEFT JOIN billing_billingdocument b ON b.customer_id = c.id
GROUP BY c.id, c.customer_code, c.display_name, c.category, c.status;

CREATE OR REPLACE VIEW vw_employee_workload AS
SELECT
    u.employee_code,
    u.first_name || ' ' || u.last_name AS employee_name,
    u.role,
    COUNT(DISTINCT c.id) AS assigned_customers,
    COUNT(DISTINCT t.id) FILTER (WHERE t.status IN ('pending', 'in_progress')) AS active_tasks,
    COUNT(DISTINCT t.id) FILTER (WHERE t.status IN ('pending', 'in_progress') AND t.due_at < NOW()) AS overdue_tasks,
    COUNT(DISTINCT t.id) FILTER (WHERE t.status = 'completed') AS completed_tasks
FROM accounts_user u
LEFT JOIN customers_customer c ON c.assigned_to_id = u.id
LEFT JOIN tasks_task t ON t.assigned_to_id = u.id
GROUP BY u.id, u.employee_code, u.first_name, u.last_name, u.role;
