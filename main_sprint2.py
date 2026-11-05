import sqlite3
import os
import pandas as pd
from src.analytics.ratios import compute_profitability_ratios, compute_leverage_and_efficiency
from src.analytics.cagr import compute_cagr
from src.analytics.cashflow_kpis import compute_cashflow_kpis, generate_capital_allocation_csv

DB_PATH = "data/n100_finance.db"

def init_db(conn):
    """Creates the financial_ratios table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS financial_ratios (
        company_id TEXT,
        year INTEGER,
        net_profit_margin_pct REAL,
        operating_profit_margin_pct REAL,
        return_on_equity_pct REAL,
        roce_pct REAL,
        return_on_assets_pct REAL,
        debt_to_equity REAL,
        high_leverage_flag INTEGER,
        interest_coverage REAL,
        icr_label TEXT,
        icr_warning_flag INTEGER,
        net_debt REAL,
        asset_turnover REAL,
        free_cash_flow_cr REAL,
        cfo_quality_score TEXT,
        capex_intensity_pct REAL,
        fcf_conversion_pct REAL,
        pattern_label TEXT,
        revenue_cagr_5yr REAL,
        revenue_cagr_5yr_flag TEXT,
        pat_cagr_5yr REAL,
        pat_cagr_5yr_flag TEXT,
        eps_cagr_5yr REAL,
        eps_cagr_5yr_flag TEXT,
        PRIMARY KEY (company_id, year)
    );
    """)
    conn.commit()

def run_sprint2_engine():
    if not os.path.exists(DB_PATH):
        print(f"⚠️ Database not found at {DB_PATH}. Please make sure your SQLite file exists.")
        return

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    # 1. Fetch Company Financial Data
    query = """
    SELECT company_id, year, sales, net_profit, operating_profit, equity_capital, reserves,
           borrowings, ebit, total_assets, other_income, interest, investments,
           operating_activity, investing_activity, financing_activity, eps, broad_sector, opm_percentage_source
    FROM company_financials
    ORDER BY company_id, year ASC
    """
    
    try:
        df = pd.read_sql_query(query, conn)
    except Exception as e:
        print(f"⚠️ Could not read company_financials table: {e}")
        print("Note: Ensure your source table exists in SQLite database.")
        conn.close()
        return

    capital_allocation_records = []
    ratios_records = []

    # Process per company
    for company_id, comp_df in df.groupby("company_id"):
        comp_df = comp_df.sort_values("year")
        years = comp_df["year"].tolist()
        
        # Historical lists for CAGR calculation
        sales_list = comp_df["sales"].tolist()
        pat_list = comp_df["net_profit"].tolist()
        eps_list = comp_df["eps"].tolist()

        cfo_pat_ratios = []
        for _, row in comp_df.iterrows():
            pat_val = row["net_profit"]
            cfo_val = row["operating_activity"]
            cfo_pat_ratios.append(cfo_val / pat_val if pat_val != 0 else None)

        for i, (_, row) in enumerate(comp_df.iterrows()):
            yr = int(row["year"])
            broad_sector = str(row.get("broad_sector", ""))
            opm_source = row.get("opm_percentage_source", None)

            # Profitability
            prof = compute_profitability_ratios(
                sales=row["sales"],
                net_profit=row["net_profit"],
                operating_profit=row["operating_profit"],
                equity_capital=row["equity_capital"],
                reserves=row["reserves"],
                borrowings=row["borrowings"],
                ebit=row["ebit"],
                total_assets=row["total_assets"],
                opm_percentage_source=opm_source,
                broad_sector=broad_sector
            )

            # Leverage & Efficiency
            lev = compute_leverage_and_efficiency(
                borrowings=row["borrowings"],
                equity_capital=row["equity_capital"],
                reserves=row["reserves"],
                operating_profit=row["operating_profit"],
                other_income=row["other_income"],
                interest=row["interest"],
                investments=row["investments"],
                sales=row["sales"],
                total_assets=row["total_assets"],
                broad_sector=broad_sector
            )

            # Cash Flow KPIs
            hist_ratios_slice = cfo_pat_ratios[max(0, i-4):i+1]  # 5-year rolling window
            cf = compute_cashflow_kpis(
                operating_activity=row["operating_activity"],
                investing_activity=row["investing_activity"],
                financing_activity=row["financing_activity"],
                sales=row["sales"],
                operating_profit=row["operating_profit"],
                historical_cfo_pat_ratios=hist_ratios_slice
            )

            # CAGR 5-Year Engine
            sales_slice = sales_list[max(0, i-5):i+1]
            pat_slice = pat_list[max(0, i-5):i+1]
            eps_slice = eps_list[max(0, i-5):i+1]

            rev_cagr, rev_flag = compute_cagr(sales_slice, 5) if len(sales_slice) == 6 else (None, "INSUFFICIENT")
            pat_cagr, pat_flag = compute_cagr(pat_slice, 5) if len(pat_slice) == 6 else (None, "INSUFFICIENT")
            eps_cagr, eps_flag = compute_cagr(eps_slice, 5) if len(eps_slice) == 6 else (None, "INSUFFICIENT")

            # Collect for CSV output
            capital_allocation_records.append({
                "company_id": company_id,
                "year": yr,
                "cfo_sign": cf["cfo_sign"],
                "cfi_sign": cf["cfi_sign"],
                "cff_sign": cf["cff_sign"],
                "pattern_label": cf["pattern_label"]
            })

            # Record for SQLite
            ratios_records.append((
                company_id, yr,
                prof["net_profit_margin_pct"],
                prof["operating_profit_margin_pct"],
                prof["return_on_equity_pct"],
                prof["roce_pct"],
                prof["return_on_assets_pct"],
                lev["debt_to_equity"],
                1 if lev["high_leverage_flag"] else 0,
                lev["interest_coverage"],
                lev["icr_label"],
                1 if lev["icr_warning_flag"] else 0,
                lev["net_debt"],
                lev["asset_turnover"],
                cf["free_cash_flow"],
                cf["cfo_quality_score"],
                cf["capex_intensity_pct"],
                cf["fcf_conversion_pct"],
                cf["pattern_label"],
                rev_cagr, rev_flag,
                pat_cagr, pat_flag,
                eps_cagr, eps_flag
            ))

    # Insert into Database
    cursor = conn.cursor()
    cursor.executemany("""
    INSERT OR REPLACE INTO financial_ratios VALUES (
        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
    );
    """, ratios_records)
    conn.commit()
    conn.close()

    # Export CSV
    generate_capital_allocation_csv(capital_allocation_records)
    print("✅ Financial Ratio Engine executed successfully!")
    print("✅ `financial_ratios` table populated in SQLite.")
    print("✅ `output/capital_allocation.csv` generated.")

if __name__ == "__main__":
    run_sprint2_engine()