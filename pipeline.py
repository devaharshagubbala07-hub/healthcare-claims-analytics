"""Reproducible synthetic claims analysis. Python standard library only.

Run: python pipeline.py
The fixture is intentionally small; all identities and records are generated.
"""
from __future__ import annotations

import csv
import json
import random
import sqlite3
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = 20260917
THRESHOLD_CENTS = 5_000_000  # Illustrative $50,000 observed annual allowed cost.
CATEGORIES = ("Professional", "Outpatient", "Pharmacy", "Emergency", "Inpatient")
CLAIM_FIELDS = ("claim_id", "member_id", "service_date", "service_category",
                "allowed_cents", "plan_paid_cents", "member_paid_cents")


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def generate_fixture():
    rng = random.Random(SEED)
    enrollment, claims = [], []

    def claim(member, month, plan, category=None, amount=None):
        category = category or rng.choices(CATEGORIES, weights=(33, 22, 40, 4, 1))[0]
        ranges = {"Professional": (4_000, 26_000), "Outpatient": (18_000, 260_000),
                  "Pharmacy": (1_500, 42_000), "Emergency": (120_000, 350_000),
                  "Inpatient": (800_000, 3_500_000)}
        amount = amount if amount is not None else rng.randint(*ranges[category])
        if month.startswith("2025"):
            amount = amount * 107 // 100
        plan_paid = amount * (80 if plan == "PPO" else 70) // 100
        claims.append(dict(zip(CLAIM_FIELDS, (f"C{len(claims) + 1:06}", member,
            f"{month}-{rng.randint(1, 28):02}", category, amount, plan_paid, amount-plan_paid))))

    for year in (2024, 2025):
        for i in range(1, 321):
            if (year == 2024 and i > 280) or (year == 2025 and i <= 20):
                continue
            member = f"M{i:04}"
            plan = "HDHP" if (i + year) % 3 == 0 else "PPO"
            start = rng.choice((1, 4, 7)) if i % 7 == 0 else 1
            end = 9 if i % 11 == 0 else 12
            months = [f"{year}-{m:02}" for m in range(start, end + 1)]
            for month in months:
                enrollment.append({"member_id": member, "month": month, "plan": plan})
                if i % 13:  # Preserve a visible group with enrollment and no claims.
                    for _ in range(rng.choice((0, 0, 1, 1, 1, 2))):
                        claim(member, month, plan)
            if i % 29 == 0 and i % 13:
                claim(member, months[-1], plan, "Inpatient", rng.randint(6_000_000, 10_500_000))

    # Four deliberate defects exercise duplicate, eligibility and accounting checks.
    claims.append(dict(claims[0]))
    claims.append(dict(claims[0], claim_id="BAD_MEMBER", member_id="M9999"))
    claims.append(dict(claims[0], claim_id="BAD_MONTH", service_date="2023-12-15"))
    claims.append(dict(claims[0], claim_id="BAD_BALANCE", allowed_cents=claims[0]["allowed_cents"]+1))
    return enrollment, claims


def build_database(enrollment, raw_claims):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript((ROOT / "sql/schema.sql").read_text())
    covered = {(e["member_id"], e["month"]) for e in enrollment}
    members = {e["member_id"] for e in enrollment}
    if len(covered) != len(enrollment):
        raise ValueError("Duplicate member-month enrollment would inflate denominators")
    for e in enrollment:
        date.fromisoformat(e["month"] + "-01")
        if e["plan"] not in ("PPO", "HDHP"):
            raise ValueError("Unknown plan in enrollment")
    db.executemany("INSERT INTO enrollment VALUES (:member_id,:month,:plan)", enrollment)
    groups = defaultdict(list)
    for source_row, row in enumerate(raw_claims, start=2):
        groups[row["claim_id"]].append((source_row, row))
    rejected, accepted = [], []
    for records in groups.values():
        conflicting = len({tuple(str(r[k]) for k in CLAIM_FIELDS) for _, r in records}) > 1
        for index, (source_row, original) in enumerate(records):
            row, reason = dict(original), None
            if conflicting:
                reason = "conflicting_claim_id"
            elif index:
                reason = "exact_duplicate"
            else:
                try:
                    service_date = date.fromisoformat(row["service_date"])
                    month = service_date.strftime("%Y-%m")
                    for key in ("allowed_cents", "plan_paid_cents", "member_paid_cents"):
                        row[key] = int(row[key])
                    if row["member_id"] not in members:
                        reason = "unknown_member"
                    elif (row["member_id"], month) not in covered:
                        reason = "outside_enrollment"
                    elif row["service_category"] not in CATEGORIES:
                        reason = "unknown_category"
                    elif min(row[k] for k in ("allowed_cents", "plan_paid_cents", "member_paid_cents")) < 0:
                        reason = "negative_amount_not_supported"
                    elif row["allowed_cents"] != row["plan_paid_cents"] + row["member_paid_cents"]:
                        reason = "cost_components_do_not_balance"
                except (ValueError, TypeError, KeyError):
                    reason = "invalid_field"
            if reason:
                rejected.append({"source_row": source_row, "claim_id": row["claim_id"], "reason": reason})
            else:
                row["month"] = month
                accepted.append(row)
    db.executemany("""INSERT INTO claims VALUES (:claim_id,:member_id,:month,:service_date,
        :service_category,:allowed_cents,:plan_paid_cents,:member_paid_cents)""", accepted)
    return db, rejected


def summarize(db):
    annual = [dict(r) for r in db.execute((ROOT / "sql/annual_summary.sql").read_text(),
                                         {"threshold": THRESHOLD_CENTS})]
    services = [dict(r) for r in db.execute((ROOT / "sql/service_summary.sql").read_text())]
    for r in annual:
        r["pmpm"] = round(r["allowed_cents"] / r["member_months"] / 100, 2)
        r["high_cost_share"] = round(100 * r["high_cost_allowed_cents"] / r["allowed_cents"], 2) if r["allowed_cents"] else 0
        r["continuous_pmpm"] = round(r["continuous_allowed_cents"] / (r["continuous_members"] * 12) / 100, 2) if r["continuous_members"] else None
    return annual, services


def run_checks(db, raw_count, rejected, annual, services):
    accepted = db.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    checks = {"source_row_reconciliation": raw_count == accepted + len(rejected),
              "foreign_keys": not db.execute("PRAGMA foreign_key_check").fetchall(),
              "member_month_reconciliation": True, "cost_component_reconciliation": True,
              "service_cost_reconciliation": True, "plan_cost_reconciliation": True}
    for r in annual:
        checks["cost_component_reconciliation"] &= r["allowed_cents"] == r["plan_paid_cents"] + r["member_paid_cents"]
        service_total = sum(s["allowed_cents"] for s in services if (s["year"],s["plan"]) == (r["year"],r["plan"]))
        checks["service_cost_reconciliation"] &= service_total == r["allowed_cents"]
        if r["plan"] == "All plans":
            mm = db.execute("SELECT COUNT(*) FROM enrollment WHERE substr(month,1,4)=?",(r["year"],)).fetchone()[0]
            checks["member_month_reconciliation"] &= r["member_months"] == mm
            checks["plan_cost_reconciliation"] &= r["allowed_cents"] == sum(a["allowed_cents"] for a in annual if a["year"]==r["year"] and a["plan"]!="All plans")
    if not all(checks.values()):
        raise AssertionError(checks)
    return {"raw_rows":raw_count,"accepted_rows":accepted,"excluded_rows":len(rejected),
            "exclusions":dict(Counter(r["reason"] for r in rejected)),"checks":checks}


def high_cost_sensitivity(db, annual):
    """Reconcile retained member-years against the original cost and exposure."""
    sql = (ROOT / "sql/high_cost_sensitivity.sql").read_text()
    rows = [dict(r) for r in db.execute(sql, {"threshold": THRESHOLD_CENTS})]
    baseline = {(a["year"], a["plan"]): a for a in annual}
    if {(r["year"], r["plan"]) for r in rows} != set(baseline):
        raise ValueError("Sensitivity scopes differ from annual summary")
    for r in rows:
        key = r["year"], r["plan"]
        a = baseline[key]
        months = r["remaining_months"]
        cents = r["remaining_allowed_cents"]
        if (months + r["excluded_months"] != a["member_months"]
                or cents + a["high_cost_allowed_cents"] != a["allowed_cents"]):
            raise ValueError(f"Sensitivity reconciliation failed for {key}")
        r["remaining_pmpm"] = round(cents / months / 100, 2) if months else None
    return rows


def main():
    enrollment, claims = generate_fixture()
    write_csv(ROOT / "data/generated/enrollment.csv", enrollment, ("member_id","month","plan"))
    write_csv(ROOT / "data/generated/claims.csv", claims, CLAIM_FIELDS)
    # Read the CSV boundary, rather than analyzing the in-memory generator objects.
    with (ROOT / "data/generated/enrollment.csv").open(newline="") as stream:
        enrolled = list(csv.DictReader(stream))
    with (ROOT / "data/generated/claims.csv").open(newline="") as stream:
        raw = list(csv.DictReader(stream))
    db, rejected = build_database(enrolled, raw)
    annual, services = summarize(db)
    quality = run_checks(db, len(raw), rejected, annual, services)
    sensitivity = high_cost_sensitivity(db, annual)
    for name, rows in (("high_cost_sensitivity", sensitivity), ("annual_summary",annual),("service_summary",services),("excluded_rows",rejected)):
        write_csv(ROOT / f"outputs/{name}.csv", rows, list(rows[0]))
    payload = {"schema_version":1,"data_kind":"synthetic","seed":SEED,
               "threshold_dollars":THRESHOLD_CENTS//100,"annual":annual,"services":services,"quality":quality}
    (ROOT / "dashboard/data.json").write_text(json.dumps(payload, indent=2)+"\n")
    template = (ROOT / "dashboard/template.html").read_text()
    embedded = json.dumps(payload).replace("<", "\\u003c")
    (ROOT / "dashboard/index.html").write_text(template.replace("__ANALYTICS_DATA__", embedded))
    (ROOT / "outputs/quality_report.json").write_text(json.dumps(quality, indent=2)+"\n")
    old, new = [r for r in annual if r["plan"]=="All plans"]
    change = (new["pmpm"] / old["pmpm"] - 1) * 100
    report = f"""# Findings from the synthetic example

These figures describe a generated dataset. They are not Merative results or population benchmarks.

| Metric | 2024 | 2025 |
| --- | ---: | ---: |
| Enrolled members | {old['members']:,} | {new['members']:,} |
| Member-months | {old['member_months']:,} | {new['member_months']:,} |
| Allowed cost PMPM | ${old['pmpm']:,.2f} | ${new['pmpm']:,.2f} |
| Members with no claims | {old['zero_claim_members']:,} | {new['zero_claim_members']:,} |
| High-cost members | {old['high_cost_members']:,} | {new['high_cost_members']:,} |
| High-cost share of allowed cost | {old['high_cost_share']:.1f}% | {new['high_cost_share']:.1f}% |

## Interpretation

Observed PMPM changed by {change:+.1f}%. The generator changes prices, enrollment and random service use. This comparison cannot isolate their individual effects or attribute a change to a program.

In 2025, {new['high_cost_members']} members reached the illustrative $50,000 threshold, accounting for {new['high_cost_share']:.1f}% of allowed cost. The threshold uses observed calendar-year cost, without annualizing a partially enrolled member's spending.

PMPM among the {new['continuous_members']} members enrolled for all 12 months of 2025 was ${new['continuous_pmpm']:,.2f}. This is a within-year sensitivity view; it does not follow the same members across both years and is not a risk-adjusted comparison.

## Validation

{quality['raw_rows']:,} source rows = {quality['accepted_rows']:,} accepted + {quality['excluded_rows']} excluded. All {len(quality['checks'])} reconciliation checks passed. The exclusions are deliberate fixture defects and are itemized in `excluded_rows.csv`.

## Next analytical questions

- Does the PMPM comparison persist in a cohort enrolled throughout both years?
- How much of the change is service mix versus unit cost?
- How sensitive is concentration to the chosen high-cost threshold?

Run `python pipeline.py` to reproduce these outputs. See `METHODOLOGY.md` for definitions and limitations.
"""
    (ROOT / "outputs/findings.md").write_text(report)
    print(json.dumps({"quality":quality,"2025_pmpm":new["pmpm"],"pmpm_change_pct":round(change,1)},indent=2))
    db.close()


if __name__ == "__main__":
    main()
