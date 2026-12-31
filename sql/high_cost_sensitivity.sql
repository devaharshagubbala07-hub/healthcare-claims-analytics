-- Classify observed costs separately for each year and scope. A member
-- switching plans may cross the threshold only in the combined population.
WITH scoped AS (
    SELECT year, plan, member_id, allowed_cents FROM member_month
    UNION ALL
    SELECT year, 'All plans', member_id, allowed_cents FROM member_month
), totals AS (
    SELECT year, plan, member_id, COUNT(*) AS months, SUM(allowed_cents) AS cost
    FROM scoped
    GROUP BY year, plan, member_id
)
SELECT year, plan,
       SUM(CASE WHEN cost >= :threshold THEN months ELSE 0 END) AS excluded_months,
       SUM(CASE WHEN cost < :threshold THEN months ELSE 0 END) AS remaining_months,
       SUM(CASE WHEN cost < :threshold THEN cost ELSE 0 END) AS remaining_allowed_cents
FROM totals
GROUP BY year, plan
ORDER BY year, plan;
