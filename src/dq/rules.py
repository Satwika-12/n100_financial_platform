"""Data Quality validation engine implementing 14 financial dataset rules."""

import pandas as pd


def evaluate_dq_rules(df: pd.DataFrame) -> list[dict]:
    """Run all 14 Data Quality validation rules and return violation records."""
    violations: list[dict] = []

    def add_violation(rule_id: str, severity: str, company_id: str, message: str) -> None:
        violations.append(
            {
                "rule_id": rule_id,
                "severity": severity,
                "company_id": company_id,
                "message": message,
            }
        )

    for idx, row in df.iterrows():
        cid = str(row.get("company_id", f"ROW_{idx}"))

        # DQ-01: Missing company_id
        if pd.isna(row.get("company_id")) or str(row.get("company_id")).strip() == "":
            add_violation("DQ-01", "CRITICAL", cid, "Missing company_id")

        # DQ-02: Missing or out-of-range fiscal year
        yr = row.get("year_num")
        if pd.isna(yr) or not (1990 <= float(yr) <= 2030):
            add_violation("DQ-02", "CRITICAL", cid, "Invalid or missing fiscal year")

        # DQ-03: Negative sales / revenue
        sales = row.get("sales")
        if pd.notna(sales) and float(sales) < 0:
            add_violation("DQ-03", "HIGH", cid, "Negative sales reported")

        # DQ-04: Balance sheet imbalance (total_assets != total_liabilities)
        ta, tl = row.get("total_assets"), row.get("total_liabilities")
        if pd.notna(ta) and pd.notna(tl) and abs(float(ta) - float(tl)) > 1.0:
            add_violation("DQ-04", "CRITICAL", cid, "Total assets do not equal total liabilities")

        # DQ-05: Negative total_assets
        if pd.notna(ta) and float(ta) <= 0:
            add_violation("DQ-05", "HIGH", cid, "Total assets must be positive")

        # DQ-06: Negative equity_capital
        eq = row.get("equity_capital")
        if pd.notna(eq) and float(eq) < 0:
            add_violation("DQ-06", "HIGH", cid, "Negative equity capital")

        # DQ-07: Negative borrowings
        borr = row.get("borrowings")
        if pd.notna(borr) and float(borr) < 0:
            add_violation("DQ-07", "MEDIUM", cid, "Negative borrowings reported")

        # DQ-08: High Debt-to-Equity (> 5.0) for non-financial sector
        de = row.get("debt_to_equity")
        sec = str(row.get("broad_sector", "")).lower()
        if pd.notna(de) and float(de) > 5.0 and "financ" not in sec and "bank" not in sec:
            add_violation("DQ-08", "HIGH", cid, "Debt-to-Equity exceeds 5.0 for non-financial company")

        # DQ-09: Extreme ROE (> 200% or < -200%)
        roe = row.get("return_on_equity_pct")
        if pd.notna(roe) and abs(float(roe)) > 200.0:
            add_violation("DQ-09", "MEDIUM", cid, "ROE exceeds +/-200% threshold")

        # DQ-10: Operating profit margin out of bounds (> 100% or < -100%)
        opm = row.get("opm_percentage")
        if pd.notna(opm) and abs(float(opm)) > 100.0:
            add_violation("DQ-10", "MEDIUM", cid, "Operating profit margin out of [-100, 100] range")

        # DQ-11: Missing broad_sector classification
        if pd.isna(row.get("broad_sector")) or str(row.get("broad_sector")).strip() == "":
            add_violation("DQ-11", "HIGH", cid, "Missing broad_sector assignment")

        # DQ-12: Negative interest expense
        interest = row.get("interest")
        if pd.notna(interest) and float(interest) < 0:
            add_violation("DQ-12", "LOW", cid, "Negative interest expense")

        # DQ-13: Missing operating cash flow
        if "operating_activity" in df.columns and pd.isna(row.get("operating_activity")):
            add_violation("DQ-13", "MEDIUM", cid, "Missing operating cash flow")

        # DQ-14: Duplicate (company_id, year_num) record
    if "company_id" in df.columns and "year_num" in df.columns:
        dups = df[df.duplicated(subset=["company_id", "year_num"], keep="first")]
        for _, drow in dups.iterrows():
            add_violation("DQ-14", "CRITICAL", str(drow.get("company_id")), "Duplicate company-year record")

    return violations
