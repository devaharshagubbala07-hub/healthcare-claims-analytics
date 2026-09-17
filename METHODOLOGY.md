# Definitions and analytical choices

## Data grain

| Table / field | Meaning |
| --- | --- |
| Enrollment row | One generated member covered for one calendar month |
| `member_id` | Synthetic identifier; contains no personal information |
| `month` | Coverage month in `YYYY-MM` format |
| `plan` | Illustrative PPO or HDHP plan design in that month |
| Claim row / `claim_id` | One simplified generated claim line with a unique identifier |
| `service_date` | Incurred date; assigned to the matching coverage month |
| `service_category` | Professional, outpatient, pharmacy, emergency or inpatient |
| `allowed_cents` | Simplified total allowed cost in integer cents |
| `plan_paid_cents` / `member_paid_cents` | Generated cost components whose sum must equal allowed cost |

Coverage is represented in full months. A member can have only one plan in a given month. The generator changes some plan assignments between years and includes turnover, partial enrollment and members with zero claims. The SQL also supports a member changing plans between months.

## Metric definitions

| Metric | Definition |
| --- | --- |
| Members | Distinct enrolled member IDs in the selected year and plan scope |
| Member-months | Count of enrollment rows in that scope, including zero-claim months |
| Allowed cost | Sum of accepted claim-line allowed amounts incurred in enrolled months |
| PMPM | Allowed cost ÷ member-months; currency is converted from cents only at presentation |
| High-cost member | At least $50,000 in observed allowed cost within the selected year and plan scope |
| High-cost share | Allowed cost associated with those members ÷ all allowed cost in scope |
| Continuous enrollment | 12 covered months within one selected calendar year and plan scope |
| Continuous PMPM | Allowed cost among continuously enrolled members ÷ their member-months |
| Prior-year change | Current PMPM ÷ prior-year PMPM − 1, within the same plan scope |

High-cost classification is recomputed within each filter selection. It uses observed spending, not annualized spending. A member who changes plans can appear in both plan-specific member counts but only once in the all-plan count. Therefore distinct member counts and high-cost member counts must not be summed across plans. Dollar totals and member-months can be summed.

The all-plan PMPM is calculated from combined cost and enrollment, rather than an unweighted mean of plan PMPMs. Its continuous-enrollment group can include a member who changes plans during the year. The within-year continuous group is **not** a matched cohort followed through both years.

## Validation decisions

- Fail the pipeline if enrollment duplicates would inflate the denominator.
- Keep the first occurrence of a byte-equivalent logical claim record; exclude later exact duplicates.
- Reject every version of a conflicting claim ID rather than arbitrarily picking one.
- Quarantine malformed dates/amounts, unknown members/categories, claims outside enrollment, unsupported negative amounts and accounting mismatches.
- Record source CSV row number, claim ID and reason for each excluded row.
- Reconcile accepted plus excluded source rows; foreign keys; member-month denominators; plan-paid plus member-paid amounts; service totals; and plan totals.
- Keep arithmetic in integer cents and round only presentation metrics.

## Limitations

The random fixture has no demographic or clinical meaning. Its costs, service probabilities and plan payment percentages were chosen to exercise the reporting logic. They do not represent plan benefits, clinical risk or actual utilization distributions.

There is no paid date, claims development period, patient encounter grouping, adjustment/reversal linkage, or adjudication status. Claim-line counts must not be interpreted as visits. A real claims implementation would need explicit handling of those concepts before use.

An increase in observed PMPM does not establish a cause. Membership changes, price assumptions, service mix and random variation all affect the result. High-cost concentration also does not measure avoidable cost or program savings.

## Reproducibility

`pipeline.py` uses seed `20260917`. Python's standard library and SQLite run the analysis without external dependencies. The eight unit tests use small hand-calculated fixtures independently of the demonstration's output values.
