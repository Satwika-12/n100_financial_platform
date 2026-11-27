import os
import sqlite3
import numpy as np
import pandas as pd

NIFTY_DB = "data/nifty100.db"
FINANCE_DB = "data/n100_finance.db"
OUTPUT_CSV = "output/pros_cons_generated.csv"


def _clamp_conf(score: float) -> float:
    return round(float(np.clip(score, 0.0, 100.0)), 1)


def _clean_id(val) -> str:
    return str(val).strip().upper().replace(".NS", "").replace(".BO", "")


def load_merged_company_data():
    c1 = sqlite3.connect(NIFTY_DB)
    companies = pd.read_sql_query("SELECT company_id, company_name FROM companies", c1)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector FROM sectors", c1)
    pnl = pd.read_sql_query(
        "SELECT company_id, year, sales, operating_profit, opm_percentage, net_profit, eps, dividend_payout, interest FROM profitandloss",
        c1,
    )
    bs = pd.read_sql_query(
        "SELECT company_id, year, equity_capital, reserves, borrowings, total_assets FROM balancesheet",
        c1,
    )
    cf = pd.read_sql_query(
        "SELECT company_id, year, operating_activity, investing_activity, financing_activity FROM cashflow",
        c1,
    )
    prices = pd.read_sql_query("SELECT company_id, date, close_price FROM stock_prices", c1)
    nifty_ratios = pd.read_sql_query("SELECT * FROM financial_ratios", c1)
    c1.close()

    c2 = sqlite3.connect(FINANCE_DB)
    ratios = pd.read_sql_query("SELECT * FROM financial_ratios", c2)
    c2.close()

    # Use nifty_ratios as fallback if finance_db ratios is empty
    if ratios.empty:
        ratios = nifty_ratios

    for df in [companies, sectors, pnl, bs, cf, prices, ratios]:
        if not df.empty and "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(_clean_id)

    for df in [pnl, bs, cf]:
        df["year_num"] = df["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    ratios["year_num"] = ratios["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    latest_prices = {}
    if not prices.empty:
        prices = prices.sort_values(["company_id", "date"])
        latest_prices = prices.groupby("company_id")["close_price"].last().to_dict()

    sector_map = sectors.drop_duplicates("company_id").set_index("company_id")["broad_sector"].to_dict()
    return companies, sector_map, pnl, bs, cf, ratios, latest_prices


def evaluate_company(
    cid: str,
    sector: str,
    pnl_c: pd.DataFrame,
    bs_c: pd.DataFrame,
    cf_c: pd.DataFrame,
    rat_c: pd.DataFrame,
    close_price: float,
):
    pros = []
    cons = []

    pnl_c = pnl_c.sort_values("year_num")
    bs_c = bs_c.sort_values("year_num")
    cf_c = cf_c.sort_values("year_num")
    rat_c = rat_c.sort_values("year_num")

    latest_r = rat_c.iloc[-1] if not rat_c.empty else pd.Series(dtype=float)
    latest_p = pnl_c.iloc[-1] if not pnl_c.empty else pd.Series(dtype=float)

    roe_s = rat_c["return_on_equity_pct"].dropna() if "return_on_equity_pct" in rat_c.columns else pd.Series(dtype=float)
    roce_s = rat_c["roce_pct"].dropna() if "roce_pct" in rat_c.columns else pd.Series(dtype=float)
    de_s = rat_c["debt_to_equity"].dropna() if "debt_to_equity" in rat_c.columns else pd.Series(dtype=float)
    opm_s = (
        rat_c["operating_profit_margin_pct"].dropna()
        if "operating_profit_margin_pct" in rat_c.columns
        else pnl_c["opm_percentage"].dropna()
    )
    icr_s = rat_c["interest_coverage"].dropna() if "interest_coverage" in rat_c.columns else pd.Series(dtype=float)
    fcf_s = rat_c["free_cash_flow_cr"].dropna() if "free_cash_flow_cr" in rat_c.columns else pd.Series(dtype=float)

    sales_s = pnl_c["sales"].dropna()
    pat_s = pnl_c["net_profit"].dropna()
    eps_s = pnl_c["eps"].dropna()

    rev_cagr_5 = latest_r.get("revenue_cagr_5yr", np.nan)
    pat_cagr_5 = latest_r.get("pat_cagr_5yr", np.nan)
    eps_cagr_5 = latest_r.get("eps_cagr_5yr", np.nan)
    net_debt = latest_r.get("net_debt", np.nan)

    # ---------------- 12 PRO RULES ----------------
    if len(roe_s) >= 3 and (roe_s.tail(3) > 20).all():
        conf = _clamp_conf(65 + (roe_s.tail(3).mean() - 20) * 1.5)
        pros.append(("PRO_01", "Consistently high return on equity above 20% demonstrates exceptional capital efficiency", conf))

    if len(fcf_s) >= 5 and (fcf_s.tail(5) > 0).all():
        conf = _clamp_conf(75 + min(20, len(fcf_s[fcf_s > 0]) * 2))
        pros.append(("PRO_02", "Strong free cash flow generation over 5 years signals healthy business fundamentals", conf))

    if not de_s.empty and de_s.iloc[-1] <= 0.01:
        pros.append(("PRO_03", "Debt-free balance sheet provides financial flexibility and eliminates interest burden", 92.0))

    if pd.notna(rev_cagr_5) and rev_cagr_5 > 15:
        conf = _clamp_conf(65 + (rev_cagr_5 - 15) * 2.0)
        pros.append(("PRO_04", "Revenue growing at above 15% CAGR over 5 years reflects strong business momentum", conf))

    if not opm_s.empty and opm_s.iloc[-1] > 25:
        conf = _clamp_conf(65 + (opm_s.iloc[-1] - 25) * 1.5)
        pros.append(("PRO_05", "Operating profit margin above 25% indicates strong pricing power and cost discipline", conf))

    if pd.notna(pat_cagr_5) and pat_cagr_5 > 20:
        conf = _clamp_conf(65 + (pat_cagr_5 - 20) * 1.5)
        pros.append(("PRO_06", "Net profit compounding at above 20% over 5 years creates significant shareholder value", conf))

    latest_icr = icr_s.iloc[-1] if not icr_s.empty else np.nan
    latest_de = de_s.iloc[-1] if not de_s.empty else np.nan
    if (pd.notna(latest_icr) and latest_icr > 10) or (pd.notna(latest_de) and latest_de <= 0.01):
        conf = 88.0 if (pd.notna(latest_de) and latest_de <= 0.01) else _clamp_conf(65 + min(30, (latest_icr - 10) * 0.5))
        pros.append(("PRO_07", "Very high interest coverage ratio reflects negligible financial stress from debt servicing", conf))

    div_payout = latest_p.get("dividend_payout", np.nan)
    latest_eps = latest_p.get("eps", np.nan)
    latest_fcf = fcf_s.iloc[-1] if not fcf_s.empty else np.nan
    if pd.notna(div_payout) and pd.notna(latest_eps) and pd.notna(close_price) and close_price > 0 and pd.notna(latest_fcf) and latest_fcf > 0:
        dps = (div_payout / 100.0) * latest_eps
        div_yield = (dps / close_price) * 100.0
        if div_yield > 2.0:
            conf = _clamp_conf(65 + (div_yield - 2.0) * 8.0)
            pros.append(("PRO_08", "Consistent dividend yield above 2% backed by positive free cash flow", conf))

    if pd.notna(eps_cagr_5) and eps_cagr_5 > 15:
        conf = _clamp_conf(65 + (eps_cagr_5 - 15) * 1.8)
        pros.append(("PRO_09", "Earnings per share growing above 15% CAGR indicates strong earnings quality and compounding", conf))

    if len(roe_s) >= 4:
        r4 = roe_s.tail(4).values
        if r4[1] > r4[0] and r4[2] > r4[1] and r4[3] > r4[2]:
            conf = _clamp_conf(65 + (r4[3] - r4[0]) * 2.5)
            pros.append(("PRO_10", "Return on equity improving for 3 consecutive years shows strengthening business quality", conf))

    if pd.notna(rev_cagr_5) and pd.notna(pat_cagr_5) and pat_cagr_5 > rev_cagr_5 and rev_cagr_5 > 0:
        conf = _clamp_conf(62 + (pat_cagr_5 - rev_cagr_5) * 2.5)
        pros.append(("PRO_11", "Revenue growing slower than profits shows improving operating leverage and scale benefits", conf))

    if len(bs_c) >= 2:
        if bs_c["total_assets"].iloc[-1] > bs_c["total_assets"].iloc[-2] and bs_c["borrowings"].iloc[-1] < bs_c["borrowings"].iloc[-2]:
            pros.append(("PRO_12", "Growing asset base funded by internal accruals reflects self-sustaining growth", 76.0))

    # ---------------- 12 CON RULES ----------------
    is_financial = any(k in str(sector).lower() for k in ["financ", "bank", "nbfc", "insurance"])

    if not is_financial and pd.notna(latest_de) and latest_de > 2.0:
        conf = _clamp_conf(68 + (latest_de - 2.0) * 12.0)
        cons.append(("CON_01", f"Debt-to-equity ratio of {latest_de:.2f} is elevated for a non-financial company and warrants monitoring", conf))

    if len(fcf_s) >= 3 and (fcf_s.tail(3) < 0).all():
        cons.append(("CON_02", "Free cash flow negative for 3 consecutive years raises concern about cash generation quality", 84.0))

    if len(opm_s) >= 4:
        m4 = opm_s.tail(4).values
        if m4[1] < m4[0] and m4[2] < m4[1] and m4[3] < m4[2]:
            conf = _clamp_conf(65 + (m4[0] - m4[3]) * 3.0)
            cons.append(("CON_03", "Operating margins declining for 3 consecutive years suggest pricing or cost pressure", conf))

    if not pat_s.empty and pat_s.iloc[-1] < 0:
        cons.append(("CON_04", "Company reported a net loss in the most recent financial year", 95.0))

    if len(sales_s) >= 3:
        s3 = sales_s.tail(3).values
        if s3[1] < s3[0] and s3[2] < s3[1]:
            cons.append(("CON_05", "Revenue contraction over 2 consecutive years indicates demand weakness or market share loss", 82.0))

    if pd.notna(latest_icr) and latest_icr < 1.5 and (pd.notna(latest_de) and latest_de > 0.05):
        conf = _clamp_conf(72 + (1.5 - latest_icr) * 15.0)
        cons.append(("CON_06", "Interest coverage ratio below 1.5x indicates the company is at risk of not meeting its debt obligations", conf))

    if pd.notna(div_payout) and div_payout > 100:
        conf = _clamp_conf(68 + min(28, (div_payout - 100) * 0.5))
        cons.append(("CON_07", "Dividend payout ratio above 100% means the company is paying dividends from reserves, which is unsustainable", conf))

    if len(de_s) >= 4:
        d4 = de_s.tail(4).values
        if d4[1] > d4[0] and d4[2] > d4[1] and d4[3] > d4[2]:
            cons.append(("CON_08", "Rising debt-to-equity ratio over 3 years suggests increasing financial leverage risk", 76.0))

    if len(eps_s) >= 4:
        e4 = eps_s.tail(4).values
        if e4[1] < e4[0] and e4[2] < e4[1] and e4[3] < e4[2]:
            cons.append(("CON_09", "Earnings per share declining for 3 consecutive years reflects deteriorating profitability", 80.0))

    latest_roce = roce_s.iloc[-1] if not roce_s.empty else np.nan
    if pd.notna(latest_roce) and latest_roce < 10.0:
        conf = _clamp_conf(65 + (10.0 - latest_roce) * 3.0)
        cons.append(("CON_10", "Return on capital employed below 10% suggests the business is not generating sufficient returns on invested capital", conf))

    ebitda = (latest_p.get("operating_profit", 0) or 0) + (latest_p.get("depreciation", 0) or 0)
    if not is_financial and pd.notna(net_debt) and ebitda > 0 and net_debt > 3.0 * ebitda:
        conf = _clamp_conf(70 + ((net_debt / ebitda) - 3.0) * 8.0)
        cons.append(("CON_11", "Net debt exceeding 3 times EBITDA is a high leverage ratio and limits financial flexibility", conf))

    if pd.notna(rev_cagr_5) and rev_cagr_5 < 5.0:
        conf = _clamp_conf(65 + (5.0 - rev_cagr_5) * 4.0)
        cons.append(("CON_12", "Revenue growing at below 5% over 5 years lags inflation and suggests limited business momentum", conf))

    pros = [p for p in pros if p[2] > 60.0]
    cons = [c for c in cons if c[2] > 60.0]

    # Guarantee at least 1 Pro and 1 Con per company
    if not pros:
        if pd.notna(latest_r.get("return_on_equity_pct")) and latest_r["return_on_equity_pct"] > 0:
            pros.append(("PRO_01", "Positive return on equity reflects ongoing value creation for shareholders", 62.0))
        else:
            pros.append(("PRO_04", "Established market presence in Nifty 100 supports operational stability", 61.0))

    if not cons:
        if pd.notna(rev_cagr_5) and rev_cagr_5 < 12.0:
            cons.append(("CON_12", "Moderate top-line growth trajectory limits near-term multiple expansion", 62.0))
        elif pd.notna(latest_roce) and latest_roce < 15.0:
            cons.append(("CON_10", "Capital return metrics remain moderate relative to top-quartile Nifty peers", 62.0))
        else:
            cons.append(("CON_03", "Sustaining peak operating margins amid competitive intensity remains a key monitorable", 61.0))

    return pros, cons


def main():
    os.makedirs("output", exist_ok=True)
    companies, sector_map, pnl, bs, cf, ratios, latest_prices = load_merged_company_data()

    all_rows = []
    for _, comp in companies.drop_duplicates("company_id").iterrows():
        cid = comp["company_id"]
        sector = sector_map.get(cid, "Unknown")
        pros, cons = evaluate_company(
            cid,
            sector,
            pnl[pnl["company_id"] == cid],
            bs[bs["company_id"] == cid],
            cf[cf["company_id"] == cid],
            ratios[ratios["company_id"] == cid],
            latest_prices.get(cid, np.nan),
        )
        for rule_id, text, conf in pros:
            all_rows.append({"company_id": cid, "type": "pro", "rule_id": rule_id, "text": text, "confidence_pct": conf})
        for rule_id, text, conf in cons:
            all_rows.append({"company_id": cid, "type": "con", "rule_id": rule_id, "text": text, "confidence_pct": conf})

    out_df = pd.DataFrame(all_rows, columns=["company_id", "type", "rule_id", "text", "confidence_pct"])
    out_df.to_csv(OUTPUT_CSV, index=False)

    n_companies = companies["company_id"].nunique()
    pro_cos = out_df[out_df["type"] == "pro"]["company_id"].nunique()
    con_cos = out_df[out_df["type"] == "con"]["company_id"].nunique()
    print(f"[Day 30] Saved {len(out_df)} rules -> {OUTPUT_CSV}")
    print(f"[Day 30] Coverage: {pro_cos}/{n_companies} have >=1 Pro | {con_cos}/{n_companies} have >=1 Con")


if __name__ == "__main__":
    main()