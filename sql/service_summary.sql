-- Attribute cost to the plan in which the member was enrolled in the service month.
WITH scoped AS (
    SELECT substr(c.month, 1, 4) AS year, e.plan, c.service_category, c.allowed_cents
    FROM claims c
    JOIN enrollment e ON e.member_id = c.member_id AND e.month = c.month
), expanded AS (
    SELECT * FROM scoped
    UNION ALL
    SELECT year, 'All plans', service_category, allowed_cents FROM scoped
)
SELECT year, plan, service_category, COUNT(*) AS claim_lines,
       SUM(allowed_cents) AS allowed_cents
FROM expanded
GROUP BY year, plan, service_category
ORDER BY year, plan, allowed_cents DESC;
