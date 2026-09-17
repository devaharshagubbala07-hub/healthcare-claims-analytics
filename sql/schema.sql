PRAGMA foreign_keys = ON;

-- Enrollment is one row per member and covered month, including zero-claim members.
CREATE TABLE enrollment (
    member_id TEXT NOT NULL,
    month TEXT NOT NULL,
    plan TEXT NOT NULL,
    PRIMARY KEY (member_id, month)
);

-- Monetary amounts remain integer cents until presentation.
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    member_id TEXT NOT NULL,
    month TEXT NOT NULL,
    service_date TEXT NOT NULL,
    service_category TEXT NOT NULL,
    allowed_cents INTEGER NOT NULL CHECK (allowed_cents >= 0),
    plan_paid_cents INTEGER NOT NULL,
    member_paid_cents INTEGER NOT NULL,
    CHECK (allowed_cents = plan_paid_cents + member_paid_cents),
    FOREIGN KEY (member_id, month) REFERENCES enrollment(member_id, month)
);

CREATE VIEW member_month AS
SELECT e.member_id, e.month, substr(e.month, 1, 4) AS year, e.plan,
       COUNT(c.claim_id) AS claim_lines,
       COALESCE(SUM(c.allowed_cents), 0) AS allowed_cents,
       COALESCE(SUM(c.plan_paid_cents), 0) AS plan_paid_cents,
       COALESCE(SUM(c.member_paid_cents), 0) AS member_paid_cents
FROM enrollment e
LEFT JOIN claims c ON c.member_id = e.member_id AND c.month = e.month
GROUP BY e.member_id, e.month, e.plan;
