# Healthcare claims analytics

A reproducible portfolio demonstration of claims reporting: **Python → SQLite → validated summaries → interactive dashboard**.

[Open the dashboard](https://devaharshagubbala07-hub.github.io/demo/) · [Read the findings](outputs/findings.md) · [Review the SQL](sql/annual_summary.sql)

## Question

How do allowed cost per member per month, service mix, and high-cost concentration differ across two reporting years and plan designs?

The analysis keeps enrollment separate from claims so that members with no claims remain in the denominator. It also shows a within-year, continuously enrolled sensitivity view.

## Provenance

This is a new portfolio demonstration developed in September 2026 with AI assistance. All member identifiers, enrollment records, costs, and claims are generated from a fixed seed. It contains no Merative data, client results, or original academic project files. The figures illustrate the reporting method; they are not healthcare benchmarks.

## Run it

Use Python 3.11 or later. No additional packages, account, or API key are required.

```sh
python pipeline.py
python -m unittest discover -s tests -v
python -m http.server 8000 --directory dashboard
```

Open `http://localhost:8000` after starting the server. You can also open the generated `dashboard/index.html` directly; its small dataset is embedded for offline use.

The pipeline regenerates the CSV inputs in `data/generated/`, validates them, runs the SQL, writes the reports, and refreshes the dashboard. The generated raw CSVs are excluded from version control; the code, aggregate outputs and dashboard are committed.

## What to review

| File | What it demonstrates |
| --- | --- |
| [pipeline.py](pipeline.py) | Deterministic input generation, CSV ingestion, quarantine rules, reconciliation, output generation |
| [sql/schema.sql](sql/schema.sql) | Member-month grain, foreign keys, integer currency and a left join retaining zero-claim enrollment |
| [sql/annual_summary.sql](sql/annual_summary.sql) | Weighted PMPM, plan filters, observed annual high-cost thresholds and continuous enrollment |
| [sql/service_summary.sql](sql/service_summary.sql) | Service cost attribution using enrollment at the time of service |
| [tests/test_analysis.py](tests/test_analysis.py) | Eight hand-calculated edge cases, including partial enrollment and plan switches |
| [outputs/findings.md](outputs/findings.md) | Results, interpretation and follow-up questions |
| [METHODOLOGY.md](METHODOLOGY.md) | Metric definitions, data dictionary and limitations |

## Quality checks

The fixture includes four deliberate defects: an exact duplicate, an unknown member, a claim outside enrollment, and unbalanced cost components. The pipeline quarantines them and records their source row numbers. Conflicting duplicate claim IDs are also handled: every conflicting version is rejected.

Six checks reconcile source rows, eligibility, member-months, cost components, service costs and plan totals. The tests independently check scenarios whose correct values can be calculated by hand.

## Scope

This example covers a simplified allowed-cost model. It does not implement adjustments, reversals, adjudication, paid-date runout, clinical quality measures, risk adjustment, or causal program evaluation. Plan payment percentages and service costs are generator assumptions.

## Updating the public demo

Run the pipeline and tests, then copy `dashboard/index.html`, `dashboard/dashboard.css` and `dashboard/dashboard.js` into the portfolio website's `demo/` directory. Keep the public demo and repository outputs from the same pipeline run.

## Service contribution to the PMPM change (2026-12-30)

This AI-assisted follow-up uses the existing synthetic outputs to answer a narrower question: **which service categories account for the increase in overall PMPM?** It does not use employer data or establish causal drivers.

| Service category | 2024 PMPM | 2025 PMPM | Change per member-month |
| --- | ---: | ---: | ---: |
| Inpatient | $411.97 | $517.35 | +$105.37 |
| Outpatient | $237.84 | $263.66 | +$25.82 |
| Pharmacy | $67.66 | $70.68 | +$3.01 |
| Emergency | $62.71 | $63.76 | +$1.05 |
| Professional | $37.50 | $39.72 | +$2.22 |
| **All services** | **$817.69** | **$955.17** | **+$137.48** |

**Finding:** inpatient claim lines account for about 76.6% of the $137.48 overall PMPM increase; outpatient accounts for another 18.8%. Inpatient claim-line frequency rose from 9.84 to 13.24 lines per 1,000 covered member-months, while average allowed cost per inpatient claim line fell from $41,861.71 to $39,076.94. Holding the earlier average cost constant, the frequency component was +$142.24 PMPM; the change in average cost per line, evaluated at the later frequency, contributed −$36.87 PMPM. These components reconcile to the inpatient change before rounding.

**Reproduce:** filter [service_summary.csv](outputs/service_summary.csv) and [annual_summary.csv](outputs/annual_summary.csv) to `All plans`. Divide service allowed cents by 100 and the corresponding year’s member-months (3,150 and 3,399). Sum the service contributions before rounding: service dollars reconcile exactly to both annual cost totals. The displayed rounded components can differ from the rounded total by a cent. For the inpatient bridge, define \(f\) as claim lines per member-month and \(c\) as dollars per claim line; calculate `(f_2025 - f_2024) * c_2024` and `f_2025 * (c_2025 - c_2024)`.

**Next investigation:** validate encounter-level grouping and compare comparable enrollment cohorts before interpreting frequency as utilization. Claim lines are not admissions, and average cost per line can reflect service mix; neither the increase nor the bridge demonstrates medical necessity, price inflation, or avoidable spending.

## Did monthly cost still rise without high-cost members?

**Yes, across both plans combined.** In this AI-assisted analysis of synthetic claims, allowed cost per member per month (PMPM) rose **19.0%** after exclusions, versus **16.8%** with everyone included. The plans moved in opposite directions.

| Population after exclusions | 2024 PMPM | 2025 PMPM | Change |
| --- | ---: | ---: | ---: |
| All plans | $552.70 | $657.49 | +19.0% |
| HDHP | $632.41 | $596.65 | −5.7% |
| PPO | $512.61 | $688.63 | +34.3% |

For each year and plan scope, remove both the allowed costs and covered months of members with at least $50,000 in observed allowed costs. Keep months with no claims. Recalculate eligibility across plans rather than adding plan results: someone who switches plans could exceed the threshold only when combined.

- 2024: exclude 9 members (102 months). Divide $1,684,633.19 by 3,048 remaining months.
- 2025: exclude 11 members (129 months). Divide $2,149,997.33 by 3,270 remaining months.

Changes use unrounded rates. This compares different annual populations, not the same people over time. It does not establish cause or savings. The next question is whether PPO use per covered month or cost per service changed.

Run `python pipeline.py` to regenerate the [six-row sensitivity table](outputs/high_cost_sensitivity.csv). The [SQL](sql/high_cost_sensitivity.sql) groups member-years before applying the threshold. The pipeline checks costs and months against the annual totals and leaves the rate blank if no months remain.
