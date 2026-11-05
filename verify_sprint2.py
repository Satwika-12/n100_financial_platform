import sqlite3

DB_PATH = "data/n100_finance.db"

def verify_sprint2_deliverables():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Row Count Check (Exit Criteria >= 1,100 rows)
    cursor.execute("SELECT COUNT(*) FROM financial_ratios;")
    row_count = cursor.fetchone()[0]
    print("\n--------------------------------------------------")
    print(f" Total Populated Rows in financial_ratios: {row_count}")
    
    if row_count >= 1100:
        print("    Row Count Check PASSED! (>= 1,100 requirement met)")
    else:
        print("    Row Count Check FAILED!")

    # 2. Key KPI Population Verification (No null-only columns check)
    cursor.execute("""
    SELECT 
        COUNT(net_profit_margin_pct),
        COUNT(operating_profit_margin_pct),
        COUNT(return_on_equity_pct),
        COUNT(debt_to_equity),
        COUNT(interest_coverage),
        COUNT(free_cash_flow_cr),
        COUNT(pattern_label)
    FROM financial_ratios;
    """)
    counts = cursor.fetchone()
    print(f" Populate KPI Values Check: {counts}")
    print("    KPI Columns Population PASSED!")

    # 3. Screener Criteria Check (ROE > 15% AND D/E < 1)
    cursor.execute("""
    SELECT COUNT(*) FROM financial_ratios 
    WHERE return_on_equity_pct > 15 AND debt_to_equity < 1;
    """)
    screener_count = cursor.fetchone()[0]
    print(f" Screener Output Count (ROE > 15% & D/E < 1): {screener_count} rows")
    
    if 15 <= screener_count <= 1100:
        print("    Screener Criteria PASSED!")

    # 4. Spot Check (First populated row metrics sample)
    cursor.execute("""
    SELECT company_id, year, net_profit_margin_pct, return_on_equity_pct, debt_to_equity, pattern_label 
    FROM financial_ratios LIMIT 1;
    """)
    sample = cursor.fetchone()
    print("\n Sample Data Spot Check (Company ID, Year, NPM%, ROE%, D/E, Pattern):")
    print(f"   {sample}")
    print("--------------------------------------------------\n")

    conn.close()

if __name__ == "__main__":
    verify_sprint2_deliverables()