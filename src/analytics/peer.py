import sqlite3
import pandas as pd
import numpy as np

def compute_peer_percentiles(df: pd.DataFrame, peer_groups_df: pd.DataFrame) -> pd.DataFrame:
    metrics_to_rank = [
        "return_on_equity_pct", "roce_pct", "net_profit_margin_pct",
        "debt_to_equity", "free_cash_flow_cr", "pat_cagr_5yr",
        "revenue_cagr_5yr", "eps_cagr_5yr", "interest_coverage", "asset_turnover"
    ]
    
    merged_df = pd.merge(df, peer_groups_df, on="company_id", how="left")
    
    unassigned_mask = merged_df["peer_group_name"].isna()
    if unassigned_mask.any():
        print("INFO: Some companies have 'No peer group assigned'. Proceeding without error.")
        merged_df["peer_group_name"] = merged_df["peer_group_name"].fillna("Unassigned")

    rank_records = []
    
    for (group_name, yr), group in merged_df.groupby(["peer_group_name", "year"]):
        if group_name == "Unassigned":
            continue
            
        for metric in metrics_to_rank:
            if metric not in group.columns:
                continue
                
            vals = group[metric].copy()
            valid_counts = vals.dropna().count()
            
            if valid_counts <= 1:
                pct_ranks = pd.Series(50.0, index=group.index)
            else:
                raw_rank = vals.rank(method="average", ascending=True)
                pct_ranks = ((raw_rank - 1) / (valid_counts - 1)) * 100.0
                
                if metric == "debt_to_equity":
                    pct_ranks = 100.0 - pct_ranks
                    
            for idx, row in group.iterrows():
                rank_records.append({
                    "company_id": row["company_id"],
                    "peer_group_name": group_name,
                    "metric": metric,
                    "value": row[metric],
                    "percentile_rank": round(pct_ranks.loc[idx], 2) if pd.notna(pct_ranks.loc[idx]) else None,
                    "year": yr
                })
                
    return pd.DataFrame(rank_records)

def save_peer_percentiles_to_db(percentiles_df: pd.DataFrame, db_path: str = "data/n100_finance.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS peer_percentiles (
        company_id TEXT,
        peer_group_name TEXT,
        metric TEXT,
        value REAL,
        percentile_rank REAL,
        year INTEGER,
        PRIMARY KEY (company_id, peer_group_name, metric, year)
    );
    """)
    
    records = percentiles_df.to_records(index=False).tolist()
    cursor.executemany("""
    INSERT OR REPLACE INTO peer_percentiles VALUES (?, ?, ?, ?, ?, ?);
    """, records)
    
    conn.commit()
    conn.close()