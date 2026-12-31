"""Small hand-calculated cases protect the analysis from plausible-looking errors."""
import unittest
from pipeline import build_database, summarize, high_cost_sensitivity


def claim(cid, member, amount, month="2025-01"):
    return dict(claim_id=cid, member_id=member, service_date=month+"-15",
                service_category="Professional", allowed_cents=amount,
                plan_paid_cents=amount, member_paid_cents=0)


class AnalysisTests(unittest.TestCase):
    def analyze(self, enrollment, claims):
        db, rejected = build_database(enrollment, claims)
        self.addCleanup(db.close)
        rows, _ = summarize(db)
        return rows, rejected

    def test_zero_claim_members_and_partial_enrollment_remain_in_denominator(self):
        e=[dict(member_id="A",month="2025-01",plan="PPO"),
           dict(member_id="A",month="2025-02",plan="PPO"),
           dict(member_id="B",month="2025-01",plan="PPO")]
        rows,_=self.analyze(e,[claim("1","A",30000)])
        all_plan=next(r for r in rows if r["plan"]=="All plans")
        self.assertEqual((all_plan["members"],all_plan["member_months"],all_plan["pmpm"]),(2,3,100))
        self.assertEqual(all_plan["zero_claim_members"],1)

    def test_combined_pmpm_is_weighted_by_member_months(self):
        e=[dict(member_id="A",month=f"2025-{m:02}",plan="PPO") for m in (1,2,3)]
        e+=[dict(member_id="B",month="2025-01",plan="HDHP")]
        rows,_=self.analyze(e,[claim("1","A",30000),claim("2","B",90000)])
        self.assertEqual(next(r["pmpm"] for r in rows if r["plan"]=="All plans"),300)

    def test_duplicate_and_outside_enrollment_are_excluded(self):
        e=[dict(member_id="A",month="2025-01",plan="PPO")]
        c=claim("1","A",100)
        _,bad=self.analyze(e,[c,c,claim("2","A",100,"2025-02")])
        self.assertEqual([r["reason"] for r in bad],["exact_duplicate","outside_enrollment"])

    def test_conflicting_claim_ids_reject_both_records(self):
        e=[dict(member_id="A",month="2025-01",plan="PPO")]
        rows,bad=self.analyze(e,[claim("1","A",100),claim("1","A",200)])
        self.assertEqual(len(bad),2)
        self.assertTrue(all(r["reason"]=="conflicting_claim_id" for r in bad))
        self.assertEqual(rows[0]["allowed_cents"],0)

    def test_threshold_is_inclusive_and_does_not_annualize_partial_members(self):
        e=[dict(member_id=m,month="2025-01",plan="PPO") for m in ("A","B")]
        rows,_=self.analyze(e,[claim("1","A",5000000),claim("2","B",4999999)])
        self.assertEqual(rows[0]["high_cost_members"],1)
        self.assertIsNone(rows[0]["continuous_pmpm"])

    def test_plan_switch_does_not_duplicate_all_plan_member(self):
        e=[dict(member_id="A",month="2025-01",plan="PPO"),
           dict(member_id="A",month="2025-02",plan="HDHP")]
        rows,_=self.analyze(e,[claim("1","A",100),claim("2","A",200,"2025-02")])
        all_plan=next(r for r in rows if r["plan"]=="All plans")
        self.assertEqual((all_plan["members"],all_plan["member_months"],all_plan["allowed_cents"]),(1,2,300))

    def test_duplicate_enrollment_fails_instead_of_inflating_counts(self):
        row=dict(member_id="A",month="2025-01",plan="PPO")
        with self.assertRaises(ValueError):
            build_database([row,row],[])

    def test_unbalanced_cost_components_are_excluded(self):
        e=[dict(member_id="A",month="2025-01",plan="PPO")]
        c=claim("1","A",100)
        c["member_paid_cents"]=1
        _,bad=self.analyze(e,[c])
        self.assertEqual(bad[0]["reason"],"cost_components_do_not_balance")

    def test_partial_year_switcher_crosses_threshold_only_across_plans(self):
        e = [dict(member_id="A", month="2025-01", plan="PPO"),
             dict(member_id="A", month="2025-02", plan="HDHP"),
             dict(member_id="B", month="2025-02", plan="HDHP"),
             dict(member_id="C", month="2025-01", plan="PPO")]
        db, bad = build_database(e, [claim("1", "A", 3_000_000),
                                     claim("2", "A", 2_000_000, "2025-02"),
                                     claim("3", "C", 20_000)])
        self.addCleanup(db.close)
        self.assertFalse(bad)
        annual, _ = summarize(db)
        rows = {r["plan"]: r for r in high_cost_sensitivity(db, annual)}
        combined = rows["All plans"]
        self.assertEqual(combined["excluded_months"], 2)
        self.assertEqual(combined["remaining_months"], 2)  # Includes B with no claims.
        self.assertEqual(combined["remaining_pmpm"], 100)
        self.assertEqual(rows["PPO"]["remaining_pmpm"], 15100)
        self.assertEqual(rows["HDHP"]["remaining_pmpm"], 10000)
        for field in ("allowed_cents", "member_months"):
            annual[0][field] += 1
            with self.assertRaisesRegex(ValueError, "reconciliation failed"):
                high_cost_sensitivity(db, annual)
            annual[0][field] -= 1

    def test_no_months_remaining_has_no_rate(self):
        db, _ = build_database([dict(member_id="A", month="2025-01", plan="PPO")],
                               [claim("1", "A", 5_000_000)])
        self.addCleanup(db.close)
        annual, _ = summarize(db)
        for row in high_cost_sensitivity(db, annual):
            self.assertEqual(row["remaining_months"], 0)
            self.assertIsNone(row["remaining_pmpm"])


if __name__ == "__main__":
    unittest.main()
