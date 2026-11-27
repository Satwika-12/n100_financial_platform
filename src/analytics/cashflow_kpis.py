import os
import sqlite3
import numpy as np
import pandas as pd

NIFTY_DB = "data/nifty100.db"
FINANCE_DB = "data/n100_finance.db"
CAP_ALLOC_CSV = "output/capital_allocation.csv"
OUT_XLSX = "output/cashflow_intelligence.xlsx"
OUT_DISTRESS = "output/distress_alerts.csv"
OUT_CHANGES = "output/pattern_changes.csv"


def _clean_id(val) -> str:
    return str(val).strip().upper().replace(".NS", "").replace(".BO", "")


def label_cfo_quality(score: float) -> str:
    if pd.isna(score):
        return "Moderate"
    if score > 1.0:
        return "High Quality"
    if score >= 0.5:
        return "Moderate"
    return "Accrual Risk"


def label_capex_intensity(pct: float) -> str:
    if pd.isna(pct):
        return "Moderate"
    if pct < 3.0:
        return "Asset Light"
    if pct <= 8.0:
        return "Moderate"
    return "Capital Intensive"


def compute_5yr_cagr(series: pd.Series) -> float:
    s = series.dropna()
    if len(s) < 2:
        return np.nan
    s_tail = s.tail(6) if len(s) >= 6 else s
    start_val = float(s_tail.iloc[0])
    end_val = float(s_tail.iloc[-1])
    n_years = len(s_tail) - 1
    if start_val > 0 and end_val > 0 and n_years > 0:
        return round(((end_val / start_val) ** (1.0 / n_years) - 1.0) * 100.0, 2)
    return np.nan


def infer_capital_allocation(cfo, cfi, cff, pat, borrow_prev, borrow_curr) -> str:
    if pd.notna(cfo) and cfo < 0 and pd.notna(cff) and cff > 0:
        return "Distress Signal"
    if pd.notna(cfo) and cfo > 0 and pd.notna(cfi) and cfi < 0 and abs(cfi) > 0.5 * cfo:
        return "Aggressive Reinvestor"
    if pd.notna(cff) and cff < 0 and pd.notna(borrow_curr) and pd.notna(borrow_prev) and borrow_curr < borrow_prev:
        return "Deleveraging"
    if pd.notna(cfo) and cfo > 0 and pd.notna(cff) and cff < 0:
        return "Cash Cow / Shareholder Return"
    if pd.notna(cfo) and cfo > 0 and pd.notna(cfi) and cfi > 0:
        return "Asset Monetizer"
    if pd.notna(cfo) and cfo < 0 and pd.notna(cfi) and cfi < 0:
        return "Cash Burn / CapEx"
    if pd.notna(pat) and pat > 0 and pd.notna(cfo) and cfo > 0:
        return "Balanced Compounder"
    return "Turnaround / Transition"


def main():
    os.makedirs("output", exist_ok=True)

    c1 = sqlite3.connect(NIFTY_DB)
    companies = pd.read_sql_query("SELECT company_id, company_name FROM companies", c1)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector FROM sectors", c1)
    pnl = pd.read_sql_query("SELECT company_id, year, sales, net_profit FROM profitandloss", c1)
    bs = pd.read_sql_query("SELECT company_id, year, borrowings FROM balancesheet", c1)
    cf = pd.read_sql_query(
        "SELECT company_id, year, operating_activity, investing_activity, financing_activity, net_cash_flow FROM cashflow",
        c1,
    )
    c1.close()

    c2 = sqlite3.connect(FINANCE_DB)
    ratios = pd.read_sql_query("SELECT company_id, year, free_cash_flow_cr, pattern_label FROM financial_ratios", c2)
    c2.close()

    for df in [companies, sectors, pnl, bs, cf, ratios]:
        if not df.empty and "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(_clean_id)

    for df in [pnl, bs, cf, ratios]:
        if not df.empty and "year" in df.columns:
            df["year_num"] = df["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    # Load Sprint 2 capital_allocation.csv if available
    cap_df = pd.DataFrame()
    if os.path.exists(CAP_ALLOC_CSV):
        cap_df = pd.read_csv(CAP_ALLOC_CSV)
        if "company_id" in cap_df.columns:
            cap_df["company_id"] = cap_df["company_id"].apply(_clean_id)
        if "year" in cap_df.columns:
            cap_df["year_num"] = cap_df["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    sector_map = sectors.drop_duplicates("company_id").set_index("company_id")["broad_sector"].to_dict()

    cf_rows = []
    distress_rows = []
    change_rows = []

    for cid in companies["company_id"].drop_duplicates():
        sector = sector_map.get(cid, "Unknown")
        p_c = pnl[pnl["company_id"] == cid].sort_values("year_num")
        b_c = bs[bs["company_id"] == cid].sort_values("year_num")
        c_c = cf[cf["company_id"] == cid].sort_values("year_num")
        r_c = ratios[ratios["company_id"] == cid].sort_values("year_num")

        merged = pd.merge(c_c, p_c[["year_num", "sales", "net_profit"]], on="year_num", how="left")
        merged = pd.merge(merged, b_c[["year_num", "borrowings"]], on="year_num", how="left")
        merged = merged.sort_values("year_num").reset_index(drop=True)

        # 1. CFO Quality Score: average CFO/PAT over last 5 years
        valid_cfo_pat = merged[(merged["net_profit"].notna()) & (merged["net_profit"] > 0) & (merged["operating_activity"].notna())].tail(5)
        if not valid_cfo_pat.empty:
            cfo_quality_score = round(float((valid_cfo_pat["operating_activity"] / valid_cfo_pat["net_profit"]).mean()), 2)
        else:
            cfo_quality_score = 0.0
        cfo_quality_label = label_cfo_quality(cfo_quality_score)

        # 2. CapEx Intensity: abs(investing_activity) / sales * 100 (latest / 5yr avg)
        valid_capex = merged[(merged["sales"].notna()) & (merged["sales"] > 0) & (merged["investing_activity"].notna())].tail(5)
        if not valid_capex.empty:
            capex_intensity_pct = round(float((valid_capex["investing_activity"].abs() / valid_capex["sales"] * 100.0).mean()), 2)
        else:
            capex_intensity_pct = 0.0
        capex_label = label_capex_intensity(capex_intensity_pct)

        # 3. FCF 5yr CAGR & FCF Conversion %
        if not r_c.empty and "free_cash_flow_cr" in r_c.columns:
            fcf_series = r_c["free_cash_flow_cr"]
        else:
            fcf_series = merged["operating_activity"] - merged["investing_activity"].abs()

        fcf_cagr_5yr = compute_5yr_cagr(fcf_series)

        latest_m = merged.iloc[-1] if not merged.empty else pd.Series(dtype=float)
        latest_cfo = latest_m.get("operating_activity", np.nan)
        latest_cfi = latest_m.get("investing_activity", np.nan)
        latest_cff = latest_m.get("financing_activity", np.nan)
        latest_pat = latest_m.get("net_profit", np.nan)
        latest_fcf = float(fcf_series.dropna().iloc[-1]) if not fcf_series.dropna().empty else np.nan

        if pd.notna(latest_fcf) and pd.notna(latest_pat) and latest_pat > 0:
            fcf_conversion_pct = round((latest_fcf / latest_pat) * 100.0, 2)
        else:
            fcf_conversion_pct = np.nan

        # 4. Distress Signal: CFO < 0 AND CFF > 0 in latest year
        distress_flag = bool(pd.notna(latest_cfo) and pd.notna(latest_cff) and (latest_cfo < 0) and (latest_cff > 0))
        if distress_flag:
            distress_rows.append({
                "company_id": cid,
                "sector": sector,
                "year": latest_m.get("year", ""),
                "cfo_cr": round(float(latest_cfo), 2),
                "cff_cr": round(float(latest_cff), 2),
                "latest_net_profit_cr": round(float(latest_pat), 2) if pd.notna(latest_pat) else np.nan,
            })

        # 5. Deleveraging flag: CFF < 0 AND borrowings declining YoY
        borrow_curr = merged["borrowings"].iloc[-1] if len(merged) >= 1 else np.nan
        borrow_prev = merged["borrowings"].iloc[-2] if len(merged) >= 2 else np.nan
        deleveraging_flag = bool(
            pd.notna(latest_cff)
            and (latest_cff < 0)
            and pd.notna(borrow_curr)
            and pd.notna(borrow_prev)
            and (borrow_curr < borrow_prev)
        )

        # 6. Capital Allocation Label (from Sprint 2 CSV or DB or inferred)
        pattern_col = None
        if not cap_df.empty:
            pattern_col = next((c for c in cap_df.columns if "pattern" in c.lower() or "label" in c.lower() or "alloc" in c.lower()), None)

        yearly_patterns = []
        if not cap_df.empty and pattern_col and cid in cap_df["company_id"].values:
            c_cap = cap_df[cap_df["company_id"] == cid].sort_values("year_num" if "year_num" in cap_df.columns else cap_df.columns[0])
            for _, crow in c_cap.iterrows():
                yearly_patterns.append((str(crow.get("year", "")), str(crow[pattern_col])))
        elif not r_c.empty and "pattern_label" in r_c.columns and r_c["pattern_label"].notna().any():
            for _, rrow in r_c.dropna(subset=["pattern_label"]).iterrows():
                yearly_patterns.append((str(rrow.get("year", "")), str(rrow["pattern_label"])))
        else:
            for idx in range(len(merged)):
                row_m = merged.iloc[idx]
                b_prev = merged["borrowings"].iloc[idx - 1] if idx > 0 else np.nan
                pat_lbl = infer_capital_allocation(
                    row_m["operating_activity"],
                    row_m["investing_activity"],
                    row_m["financing_activity"],
                    row_m["net_profit"],
                    b_prev,
                    row_m["borrowings"],
                )
                yearly_patterns.append((str(row_m["year"]), pat_lbl))

        capital_allocation_label = yearly_patterns[-1][1] if yearly_patterns else "Balanced Compounder"

        # Day 32: Track YoY pattern changes
        if len(yearly_patterns) >= 2:
            prev_yr, prev_pat = yearly_patterns[-2]
            curr_yr, curr_pat = yearly_patterns[-1]
            if prev_pat != curr_pat:
                change_rows.append({
                    "company_id": cid,
                    "sector": sector,
                    "previous_year": prev_yr,
                    "previous_pattern": prev_pat,
                    "latest_year": curr_yr,
                    "latest_pattern": curr_pat,
                    "transition": f"{prev_pat} -> {curr_pat}",
                })

        cf_rows.append({
            "company_id": cid,
            "sector": sector,
            "cfo_quality_score": cfo_quality_score,
            "cfo_quality_label": cfo_quality_label,
            "capex_intensity_pct": capex_intensity_pct,
            "capex_label": capex_label,
            "fcf_cagr_5yr": fcf_cagr_5yr,
            "fcf_conversion_pct": fcf_conversion_pct,
            "distress_flag": distress_flag,
            "deleveraging_flag": deleveraging_flag,
            "capital_allocation_label": capital_allocation_label,
        })

    out_df = pd.DataFrame(cf_rows)
    distress_df = pd.DataFrame(distress_rows, columns=["company_id", "sector", "year", "cfo_cr", "cff_cr", "latest_net_profit_cr"])
    changes_df = pd.DataFrame(change_rows, columns=["company_id", "sector", "previous_year", "previous_pattern", "latest_year", "latest_pattern", "transition"])

    # Distribution summary sheet in cashflow_intelligence.xlsx
    dist_summary = (
        out_df["capital_allocation_label"]
        .value_counts()
        .reset_index()
        .rename(columns={"index": "capital_allocation_pattern", "count": "company_count", "capital_allocation_label": "capital_allocation_pattern"})
    )
    if dist_summary.columns[0] == dist_summary.columns[1]:
        dist_summary.columns = ["capital_allocation_pattern", "company_count"]

    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        out_df.to_excel(writer, sheet_name="CashFlow_Intelligence", index=False)
        dist_summary.to_excel(writer, sheet_name="Allocation_Distribution", index=False)

    distress_df.to_csv(OUT_DISTRESS, index=False)
    changes_df.to_csv(OUT_CHANGES, index=False)

    print(f"[Day 31 & 32] Saved {len(out_df)} companies -> {OUT_XLSX}")
    print(f"[Day 31] Distress alerts flagged: {len(distress_df)} -> {OUT_DISTRESS}")
    print(f"[Day 32] YoY Capital Allocation pattern changes: {len(changes_df)} -> {OUT_CHANGES}")
    print("\nCapital Allocation Distribution (Latest Year):")
    print(dist_summary.to_string(index=False))


if __name__ == "__main__":
    main()


def compute_cashflow_kpis(
    cfo: float,
    cfi: float,
    cff: float,
    sales: float,
    net_profit: float,
    cfo_pat_history: list[float] | None = None,
) -> dict:
    """Compute Free Cash Flow, CFO quality score, and capital allocation pattern label."""
    fcf = cfo + cfi
    cfo_pat = round(cfo / net_profit, 4) if net_profit and net_profit != 0 else None
    quality = label_cfo_quality(cfo_pat) if cfo_pat is not None else "N/A"
    if cfo > 0 and cfi < 0 and cff < 0:
        pattern = "Shareholder Returns"
    elif cfo > 0 and cfi < 0 and cff > 0:
        pattern = "Growth Expansion"
    else:
        pattern = "Mixed / Restructuring"
    return {
        "free_cash_flow": fcf,
        "cfo_to_pat": cfo_pat,
        "cfo_quality_score": quality,
        "pattern_label": pattern,
    }
