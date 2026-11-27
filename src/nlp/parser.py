import os
import re
import sqlite3
import pandas as pd

INPUT_XLSX = "data/analysis.xlsx"
DB_PATH = "data/n100_finance.db"
OUTPUT_PARSED = "output/analysis_parsed.csv"
OUTPUT_FAILURES = "output/parse_failures.csv"
OUTPUT_DIVERGENCE = "output/cagr_divergence_review.csv"

TARGET_FIELDS = [
    "compounded_sales_growth",
    "compounded_profit_growth",
    "stock_price_cagr",
    "roe",
]

PATTERN = re.compile(r"(\d+)\s*Years?:?\s*([-\d.]+)%", re.IGNORECASE)


def load_analysis_excel(filepath: str) -> pd.DataFrame:
    preview = pd.read_excel(filepath, sheet_name="Analysis", nrows=2)
    skip = 1 if "company_id" not in preview.columns else 0
    df = pd.read_excel(filepath, sheet_name="Analysis", skiprows=skip)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def parse_analysis_fields(df: pd.DataFrame):
    parsed_rows = []
    failure_rows = []

    for _, row in df.iterrows():
        company_id = str(row.get("company_id", "")).strip()
        row_id = row.get("id", None)

        for field in TARGET_FIELDS:
            raw_val = row.get(field, None)
            if pd.isna(raw_val) or str(raw_val).strip() == "":
                failure_rows.append({
                    "id": row_id,
                    "company_id": company_id,
                    "metric_type": field,
                    "raw_text": "",
                    "reason": "Empty or missing value",
                })
                continue

            raw_str = str(raw_val).strip()
            match = PATTERN.search(raw_str)

            if match:
                parsed_rows.append({
                    "company_id": company_id,
                    "metric_type": field,
                    "period_years": int(match.group(1)),
                    "value_pct": float(match.group(2)),
                })
            else:
                failure_rows.append({
                    "id": row_id,
                    "company_id": company_id,
                    "metric_type": field,
                    "raw_text": raw_str,
                    "reason": "Did not match regex pattern",
                })

    return pd.DataFrame(parsed_rows), pd.DataFrame(failure_rows)


def cross_validate_cagr(parsed_df: pd.DataFrame, db_path: str) -> pd.DataFrame:
    if not os.path.exists(db_path) or parsed_df.empty:
        return pd.DataFrame()

    conn = sqlite3.connect(db_path)
    ratios_df = pd.read_sql_query("SELECT * FROM financial_ratios", conn)
    conn.close()

    ratios_df = ratios_df.sort_values(["company_id", "year"])
    latest_ratios = ratios_df.groupby("company_id", as_index=False).last()

    col_map = {
        ("compounded_sales_growth", 5): "revenue_cagr_5yr",
        ("compounded_profit_growth", 5): "pat_cagr_5yr",
        ("roe", 5): "return_on_equity_pct",
    }

    flagged = []
    for _, row in parsed_df.iterrows():
        key = (row["metric_type"], row["period_years"])
        db_col = col_map.get(key)
        if not db_col or db_col not in latest_ratios.columns:
            continue

        comp = latest_ratios[latest_ratios["company_id"] == row["company_id"]]
        if comp.empty:
            continue

        db_val = comp.iloc[0][db_col]
        if pd.notna(db_val):
            diff = abs(float(row["value_pct"]) - float(db_val))
            if diff > 5.0:
                flagged.append({
                    "company_id": row["company_id"],
                    "metric_type": row["metric_type"],
                    "period_years": row["period_years"],
                    "parsed_value_pct": row["value_pct"],
                    "ratio_engine_pct": round(float(db_val), 2),
                    "divergence_pct": round(diff, 2),
                    "status": "MANUAL_REVIEW (>5% divergence)",
                })

    return pd.DataFrame(flagged)


def main():
    os.makedirs("output", exist_ok=True)
    df = load_analysis_excel(INPUT_XLSX)
    parsed_df, failures_df = parse_analysis_fields(df)

    parsed_df.to_csv(OUTPUT_PARSED, index=False)
    failures_df.to_csv(OUTPUT_FAILURES, index=False)

    div_df = cross_validate_cagr(parsed_df, DB_PATH)
    div_df.to_csv(OUTPUT_DIVERGENCE, index=False)

    print(f"[Day 29] Parsed: {len(parsed_df)} | Failures: {len(failures_df)} | Divergences >5%: {len(div_df)}")


if __name__ == "__main__":
    main()