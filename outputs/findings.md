# Findings from the synthetic example

These figures describe a generated dataset. They are not Merative results or population benchmarks.

| Metric | 2024 | 2025 |
| --- | ---: | ---: |
| Enrolled members | 280 | 300 |
| Member-months | 3,150 | 3,399 |
| Allowed cost PMPM | $817.69 | $955.17 |
| Members with no claims | 22 | 23 |
| High-cost members | 9 | 11 |
| High-cost share of allowed cost | 34.6% | 33.8% |

## Interpretation

Observed PMPM changed by +16.8%. The generator changes prices, enrollment and random service use. This comparison cannot isolate their individual effects or attribute a change to a program.

In 2025, 11 members reached the illustrative $50,000 threshold, accounting for 33.8% of allowed cost. The threshold uses observed calendar-year cost, without annualizing a partially enrolled member's spending.

PMPM among the 248 members enrolled for all 12 months of 2025 was $927.19. This is a within-year sensitivity view; it does not follow the same members across both years and is not a risk-adjusted comparison.

## Validation

5,023 source rows = 5,019 accepted + 4 excluded. All 6 reconciliation checks passed. The exclusions are deliberate fixture defects and are itemized in `excluded_rows.csv`.

## Next analytical questions

- Does the PMPM comparison persist in a cohort enrolled throughout both years?
- How much of the change is service mix versus unit cost?
- How sensitive is concentration to the chosen high-cost threshold?

Run `python pipeline.py` to reproduce these outputs. See `METHODOLOGY.md` for definitions and limitations.
