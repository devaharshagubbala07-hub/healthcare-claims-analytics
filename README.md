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
