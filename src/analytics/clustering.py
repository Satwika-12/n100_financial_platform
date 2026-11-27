"""KMeans clustering, cluster profiling, correlation heatmap, outlier detection, and portfolio stats."""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

DB_PATH = Path("data/nifty100.db")
OUTPUT_DIR = Path("output")
REPORTS_DIR = Path("reports")

FEATURES = [
    "return_on_equity_pct",
    "debt_to_equity",
    "revenue_cagr_5yr",
    "fcf_cagr_5yr",
    "operating_profit_margin_pct",
]

CORRELATION_KPIS = [
    "return_on_equity_pct",
    "roce_pct",
    "net_profit_margin_pct",
    "operating_profit_margin_pct",
    "debt_to_equity",
    "free_cash_flow_cr",
    "revenue_cagr_5yr",
    "pat_cagr_5yr",
    "fcf_cagr_5yr",
    "interest_coverage",
]


def compute_5yr_cagr_series(df_ratios: pd.DataFrame, value_col: str, out_name: str) -> pd.Series:
    """Compute 5-year CAGR per company from historical values."""
    df_sorted = df_ratios.sort_values(["company_id", "year_num"])
    cagr_map = {}

    for cid, grp in df_sorted.groupby("company_id"):
        grp_valid = grp.dropna(subset=[value_col])
        if len(grp_valid) >= 6:
            end_val = float(grp_valid.iloc[-1][value_col])
            start_val = float(grp_valid.iloc[-6][value_col])
            if start_val > 0 and end_val > 0:
                cagr_map[cid] = ((end_val / start_val) ** (1.0 / 5.0) - 1.0) * 100.0
            else:
                cagr_map[cid] = np.nan
        elif len(grp_valid) >= 2:
            n_years = len(grp_valid) - 1
            end_val = float(grp_valid.iloc[-1][value_col])
            start_val = float(grp_valid.iloc[0][value_col])
            if start_val > 0 and end_val > 0:
                cagr_map[cid] = ((end_val / start_val) ** (1.0 / n_years) - 1.0) * 100.0
            else:
                cagr_map[cid] = np.nan
        else:
            cagr_map[cid] = np.nan

    return pd.Series(cagr_map, name=out_name)


def load_latest_company_metrics(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Load latest-year financial KPIs and sector metadata for all 92 companies."""
    conn = sqlite3.connect(db_path)
    companies = pd.read_sql_query("SELECT company_id, company_name, roe_percentage, roce_percentage FROM companies", conn)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector, sub_sector, market_cap_category FROM sectors", conn)
    ratios = pd.read_sql_query("SELECT * FROM financial_ratios", conn)
    conn.close()

    fcf_cagr_series = compute_5yr_cagr_series(ratios, "free_cash_flow_cr", "fcf_cagr_5yr")
    rev_cagr_calc = compute_5yr_cagr_series(ratios, "sales", "rev_cagr_calc")

    ratios_sorted = ratios.sort_values(["company_id", "year_num"])
    latest_ratios = ratios_sorted.groupby("company_id", as_index=False).last()

    if "opm_percentage" in latest_ratios.columns:
        latest_ratios["operating_profit_margin_pct"] = latest_ratios["opm_percentage"]

    df = companies.merge(sectors, on="company_id", how="left")
    ratio_cols = [c for c in latest_ratios.columns if c not in ["broad_sector"]]
    df = df.merge(latest_ratios[ratio_cols], on="company_id", how="left")
    df = df.merge(fcf_cagr_series, left_on="company_id", right_index=True, how="left")
    df = df.merge(rev_cagr_calc, left_on="company_id", right_index=True, how="left")

    # Use calculated 5-year revenue CAGR if stored column is constant or missing
    if df["revenue_cagr_5yr"].nunique(dropna=True) <= 1:
        df["revenue_cagr_5yr"] = df["rev_cagr_calc"]
    else:
        df["revenue_cagr_5yr"] = df["revenue_cagr_5yr"].fillna(df["rev_cagr_calc"])

    # Prefer clean percentage ROE/ROCE where ratio spikes occur
    df["return_on_equity_pct"] = pd.to_numeric(df["return_on_equity_pct"], errors="coerce")
    bad_roe = df["return_on_equity_pct"].isna() | (df["return_on_equity_pct"].abs() > 200)
    df.loc[bad_roe, "return_on_equity_pct"] = pd.to_numeric(df.loc[bad_roe, "roe_percentage"], errors="coerce")

    df["roce_pct"] = pd.to_numeric(df["roce_pct"], errors="coerce")
    bad_roce = df["roce_pct"].isna() | (df["roce_pct"].abs() > 200)
    df.loc[bad_roce, "roce_pct"] = pd.to_numeric(df.loc[bad_roce, "roce_percentage"], errors="coerce")

    return df


def impute_with_sector_median(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Impute missing feature values using broad_sector median, falling back to overall median."""
    df_imp = df.copy()
    for col in feature_cols:
        df_imp[col] = pd.to_numeric(df_imp[col], errors="coerce")
        sector_medians = df_imp.groupby("broad_sector")[col].transform("median")
        df_imp[col] = df_imp[col].fillna(sector_medians)
        df_imp[col] = df_imp[col].fillna(df_imp[col].median())
        df_imp[col] = df_imp[col].fillna(0.0)
    return df_imp


def clip_clustering_outliers(df_imp: pd.DataFrame) -> pd.DataFrame:
    """Winsorize extreme financial ratio spikes prior to StandardScaler so clusters stay well-balanced."""
    df_clean = df_imp.copy()
    clip_bounds = {
        "return_on_equity_pct": (-40.0, 80.0),
        "debt_to_equity": (0.0, 10.0),
        "revenue_cagr_5yr": (-30.0, 60.0),
        "fcf_cagr_5yr": (-50.0, 80.0),
        "operating_profit_margin_pct": (-30.0, 75.0),
    }
    for col, (low, high) in clip_bounds.items():
        df_clean[col] = df_clean[col].clip(lower=low, upper=high)
    return df_clean


def generate_elbow_plot(X_scaled: np.ndarray, output_path: Path) -> None:
    """Compute inertia for k=2..10 and save elbow curve plot."""
    k_values = list(range(2, 11))
    inertias = []
    for k in k_values:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        km.fit(X_scaled)
        inertias.append(km.inertia_)

    plt.figure(figsize=(9, 5))
    plt.plot(k_values, inertias, marker="o", linewidth=2, color="#1f4e78")
    plt.axvline(x=5, color="#c00000", linestyle="--", linewidth=1.5, label="Selected k = 5")
    plt.title("KMeans Elbow Plot (Inertia vs Number of Clusters k)", fontsize=13, fontweight="bold")
    plt.xlabel("Number of Clusters (k)", fontsize=11)
    plt.ylabel("Inertia (Within-Cluster Sum of Squares)", fontsize=11)
    plt.xticks(k_values)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def assign_cluster_archetypes(df_clustered: pd.DataFrame) -> dict[int, str]:
    """Assign descriptive archetype labels to the 5 clusters based on centroid financial profiles."""
    archetype_pool = [
        "High-Quality Compounders",
        "Defensive Dividend Payers",
        "Value Cyclicals",
        "Distressed or Turnaround",
        "Emerging Growth",
    ]

    profile = df_clustered.groupby("cluster_id")[FEATURES].median()
    assigned: dict[int, str] = {}
    remaining_clusters = set(profile.index.tolist())

    # 1. Distressed or Turnaround: highest Debt-to-Equity & lowest ROE
    distressed_score = profile["debt_to_equity"].rank(ascending=False) + profile["return_on_equity_pct"].rank(ascending=True)
    c_distressed = int(distressed_score.loc[list(remaining_clusters)].idxmax())
    assigned[c_distressed] = "Distressed or Turnaround"
    remaining_clusters.remove(c_distressed)

    # 2. High-Quality Compounders: highest combined ROE + OPM + Revenue CAGR
    hq_score = (
        profile["return_on_equity_pct"].rank(ascending=True)
        + profile["operating_profit_margin_pct"].rank(ascending=True)
        + profile["revenue_cagr_5yr"].rank(ascending=True)
    )
    c_hq = int(hq_score.loc[list(remaining_clusters)].idxmax())
    assigned[c_hq] = "High-Quality Compounders"
    remaining_clusters.remove(c_hq)

    # 3. Emerging Growth: highest Revenue CAGR + FCF CAGR
    growth_score = profile["revenue_cagr_5yr"].rank(ascending=True) + profile["fcf_cagr_5yr"].rank(ascending=True)
    c_growth = int(growth_score.loc[list(remaining_clusters)].idxmax())
    assigned[c_growth] = "Emerging Growth"
    remaining_clusters.remove(c_growth)

    # 4. Defensive Dividend Payers: higher ROE + lower D/E among remaining two
    defensive_score = profile["return_on_equity_pct"].rank(ascending=True) + profile["debt_to_equity"].rank(ascending=False)
    c_defensive = int(defensive_score.loc[list(remaining_clusters)].idxmax())
    assigned[c_defensive] = "Defensive Dividend Payers"
    remaining_clusters.remove(c_defensive)

    # 5. Value Cyclicals: remaining cluster
    c_value = int(list(remaining_clusters)[0])
    assigned[c_value] = "Value Cyclicals"

    assert set(assigned.values()) == set(archetype_pool)
    return assigned


def generate_correlation_heatmap(df_imputed: pd.DataFrame, output_path: Path) -> None:
    """Generate annotated Pearson correlation matrix heatmap for 10 core KPIs."""
    corr_df = df_imputed[CORRELATION_KPIS].corr(method="pearson")

    short_labels = [
        "ROE %",
        "ROCE %",
        "Net Margin %",
        "OPM %",
        "Debt/Equity",
        "FCF (Cr)",
        "Rev CAGR 5Y",
        "PAT CAGR 5Y",
        "FCF CAGR 5Y",
        "ICR",
    ]

    plt.figure(figsize=(11, 8.5))
    sns.heatmap(
        corr_df,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        vmin=-1.0,
        vmax=1.0,
        center=0.0,
        xticklabels=short_labels,
        yticklabels=short_labels,
        linewidths=0.5,
    )
    plt.title("Pearson Correlation Matrix of 10 Financial KPIs (Nifty 100 Latest Year)", fontsize=13, fontweight="bold")
    plt.xticks(rotation=35, ha="right")
    plt.yticks(rotation=0)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def generate_outlier_report(df_raw: pd.DataFrame, output_path: Path) -> pd.DataFrame:
    """Compute sector-level Z-scores and flag companies where |Z| > 3 in any KPI."""
    outlier_rows = []
    for kpi in CORRELATION_KPIS:
        vals = pd.to_numeric(df_raw[kpi], errors="coerce")
        sector_mean = vals.groupby(df_raw["broad_sector"]).transform("mean")
        sector_std = vals.groupby(df_raw["broad_sector"]).transform("std")
        z_scores = (vals - sector_mean) / sector_std.replace(0, np.nan)

        flagged_mask = z_scores.abs() > 3.0
        for idx in df_raw[flagged_mask].index:
            outlier_rows.append(
                {
                    "company_id": df_raw.loc[idx, "company_id"],
                    "company_name": df_raw.loc[idx, "company_name"],
                    "broad_sector": df_raw.loc[idx, "broad_sector"],
                    "metric": kpi,
                    "value": round(float(vals.loc[idx]), 4),
                    "sector_mean": round(float(sector_mean.loc[idx]), 4),
                    "sector_std": round(float(sector_std.loc[idx]), 4),
                    "z_score": round(float(z_scores.loc[idx]), 4),
                }
            )

    outliers_df = pd.DataFrame(
        outlier_rows,
        columns=["company_id", "company_name", "broad_sector", "metric", "value", "sector_mean", "sector_std", "z_score"],
    )
    outliers_df.to_csv(output_path, index=False)
    return outliers_df


def generate_portfolio_stats(df_raw: pd.DataFrame, output_path: Path) -> pd.DataFrame:
    """Compute P10, P25, P50, P75, P90, Mean, Std across all 92 companies for each KPI."""
    stats_rows = []
    for kpi in CORRELATION_KPIS:
        s = pd.to_numeric(df_raw[kpi], errors="coerce").dropna()
        stats_rows.append(
            {
                "metric": kpi,
                "count": int(len(s)),
                "p10": round(float(np.percentile(s, 10)), 4) if len(s) else np.nan,
                "p25": round(float(np.percentile(s, 25)), 4) if len(s) else np.nan,
                "p50": round(float(np.percentile(s, 50)), 4) if len(s) else np.nan,
                "p75": round(float(np.percentile(s, 75)), 4) if len(s) else np.nan,
                "p90": round(float(np.percentile(s, 90)), 4) if len(s) else np.nan,
                "mean": round(float(s.mean()), 4) if len(s) else np.nan,
                "std": round(float(s.std()), 4) if len(s) else np.nan,
            }
        )

    stats_df = pd.DataFrame(stats_rows)
    stats_df.to_csv(output_path, index=False)
    return stats_df


def run_clustering_and_profiling(db_path: Path = DB_PATH) -> pd.DataFrame:
    """Execute Day 36 KMeans clustering and Day 37 profiling and statistical outputs."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    df_raw = load_latest_company_metrics(db_path)
    df_imp = impute_with_sector_median(df_raw, CORRELATION_KPIS)
    df_clean = clip_clustering_outliers(df_imp)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(df_clean[FEATURES].values)

    generate_elbow_plot(X_scaled, REPORTS_DIR / "elbow_plot.png")

    kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
    cluster_ids = kmeans.fit_predict(X_scaled)
    distances = kmeans.transform(X_scaled)
    dist_to_assigned = [round(float(distances[i, cid]), 4) for i, cid in enumerate(cluster_ids)]

    df_clean["cluster_id"] = cluster_ids
    df_clean["distance_from_centroid"] = dist_to_assigned

    name_map = assign_cluster_archetypes(df_clean)
    df_clean["cluster_name"] = df_clean["cluster_id"].map(name_map)

    labels_df = df_clean[["company_id", "cluster_id", "cluster_name", "distance_from_centroid"]].copy()
    labels_df.to_csv(OUTPUT_DIR / "cluster_labels.csv", index=False)

    print("\n--- CLUSTER MEDIAN PROFILES ---")
    print(df_clean.groupby(["cluster_id", "cluster_name"])[FEATURES].median().round(2).to_string())
    print("\n--- CLUSTER COUNTS & SAMPLE COMPANIES ---")
    for cname, grp in df_clean.groupby("cluster_name"):
        sample = ", ".join(grp["company_id"].head(5).tolist())
        print(f"{cname} ({len(grp)}): {sample}")

    generate_correlation_heatmap(df_clean, REPORTS_DIR / "correlation_heatmap.png")
    outliers_df = generate_outlier_report(df_raw, OUTPUT_DIR / "outlier_report.csv")
    print(f"\nOutliers detected (|Z| > 3): {len(outliers_df)} records")
    generate_portfolio_stats(df_raw, OUTPUT_DIR / "portfolio_stats.csv")
    print("Day 36 & Day 37 deliverables updated successfully.")

    return labels_df


if __name__ == "__main__":
    run_clustering_and_profiling()