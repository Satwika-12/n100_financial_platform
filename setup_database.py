import sqlite3
import os

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "n100_finance.db")

def setup_dummy_database():
    # 1. Ensure directory exists
    if not os.path.exists(DB_DIR):
        os.makedirs(DB_DIR)
        print(f"📁 Created directory: {DB_DIR}")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 2. Create Source Table `company_financials`
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS company_financials (
        company_id TEXT,
        year INTEGER,
        sales REAL,
        net_profit REAL,
        operating_profit REAL,
        equity_capital REAL,
        reserves REAL,
        borrowings REAL,
        ebit REAL,
        total_assets REAL,
        other_income REAL,
        interest REAL,
        investments REAL,
        operating_activity REAL,
        investing_activity REAL,
        financing_activity REAL,
        eps REAL,
        broad_sector TEXT,
        opm_percentage_source REAL,
        PRIMARY KEY (company_id, year)
    );
    """)

    # 3. Seed Sample Records for 92 companies over multiple years (mock test verification)
    sample_data = []
    sectors = ["Manufacturing", "Financials", "IT", "Consumer"]

    for comp_idx in range(1, 93):
        comp_id = f"COMP_{comp_idx:03d}"
        sector = sectors[comp_idx % len(sectors)]
        
        for yr in range(2015, 2027):  # 12 years of data = ~1,104 total rows
            sales = 1000.0 + (yr - 2015) * 100
            net_profit = 150.0 + (yr - 2015) * 15
            operating_profit = 200.0 + (yr - 2015) * 20
            equity_capital = 100.0
            reserves = 400.0 + (yr - 2015) * 50
            borrowings = 0.0 if sector == "IT" else (8000.0 if sector == "Financials" else 200.0)
            ebit = 220.0 + (yr - 2015) * 20
            total_assets = 1500.0 + (yr - 2015) * 100
            other_income = 10.0
            interest = 0.0 if sector == "IT" else 20.0
            investments = 50.0
            operating_activity = 180.0 + (yr - 2015) * 15
            investing_activity = -80.0
            financing_activity = -40.0
            eps = net_profit / 10.0
            opm_source = (operating_profit / sales) * 100

            sample_data.append((
                comp_id, yr, sales, net_profit, operating_profit, equity_capital,
                reserves, borrowings, ebit, total_assets, other_income, interest,
                investments, operating_activity, investing_activity, financing_activity,
                eps, sector, opm_source
            ))

    cursor.executemany("""
    INSERT OR REPLACE INTO company_financials VALUES (
        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
    );
    """, sample_data)

    conn.commit()
    conn.close()
    print(f"✅ SQLite Database successfully initialized at `{DB_PATH}` with {len(sample_data)} rows!")

if __name__ == "__main__":
    setup_dummy_database()
    