-- The all-plan population is aggregated from member-month rows, never from
-- averages of plan PMPMs. This preserves the denominator when plan sizes differ.
WITH scoped AS (
    SELECT * FROM member_month
    UNION ALL
    SELECT member_id, month, year, 'All plans', claim_lines,
           allowed_cents, plan_paid_cents, member_paid_cents
    FROM member_month
), member_year AS (
    SELECT year, plan, member_id, COUNT(*) AS covered_months,
           SUM(claim_lines) AS claim_lines,
           SUM(allowed_cents) AS allowed_cents,
           SUM(plan_paid_cents) AS plan_paid_cents,
           SUM(member_paid_cents) AS member_paid_cents
    FROM scoped
    GROUP BY year, plan, member_id
)
SELECT year, plan, COUNT(*) AS members, SUM(covered_months) AS member_months,
       SUM(claim_lines) AS claim_lines, SUM(allowed_cents) AS allowed_cents,
       SUM(plan_paid_cents) AS plan_paid_cents,
       SUM(member_paid_cents) AS member_paid_cents,
       SUM(CASE WHEN claim_lines = 0 THEN 1 ELSE 0 END) AS zero_claim_members,
       SUM(CASE WHEN allowed_cents >= :threshold THEN 1 ELSE 0 END) AS high_cost_members,
       SUM(CASE WHEN allowed_cents >= :threshold THEN allowed_cents ELSE 0 END) AS high_cost_allowed_cents,
       SUM(CASE WHEN covered_months = 12 THEN 1 ELSE 0 END) AS continuous_members,
       SUM(CASE WHEN covered_months = 12 THEN allowed_cents ELSE 0 END) AS continuous_allowed_cents
FROM member_year
GROUP BY year, plan
ORDER BY year, plan;
