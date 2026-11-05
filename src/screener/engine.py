import yaml
import pandas as pd
import numpy as np
from typing import Dict, Any

def load_screener_config(config_path: str = "config/screener_config.yaml") -> Dict[str, Any]:
    with open(config_path, "r") as file:
        return yaml.safe_load(file)

def winsorize_series(series: pd.Series, p_low: float = 0.10, p_high: float = 0.90) -> pd.Series:
    clean_series = series.dropna()
    if len(clean_series) == 0:
        return series
    q_low = clean_series.quantile(p_low)
    q_high = clean_series.quantile(p_high)
    return series.clip(lower=q_low, upper=q_high)

def min_max_scale(series: pd.Series) -> pd.Series:
    min_val = series.min()
    max_val = series.max()
    if pd.isna(min_val) or pd.isna(max_val) or min_val == max_val:
        return pd.Series(50.0, index=series.index)
    return ((series - min_val) / (max_val - min_val)) * 100.0

def compute_composite_quality_score(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    
    roe_w = min_max_scale(winsorize_series(df["return_on_equity_pct"]))
    roce_w = min_max_scale(winsorize_series(df["roce_pct"]))
    npm_w = min_max_scale(winsorize_series(df["net_profit_margin_pct"]))
    prof_score = (0.15 * roe_w) + (0.10 * roce_w) + (0.10 * npm_w)

    fcf_cagr_w = min_max_scale(winsorize_series(df.get("fcf_cagr_5yr", pd.Series(0, index=df.index))))
    cfo_pat_w = min_max_scale(winsorize_series(df.get("cfo_pat_ratio", pd.Series(1.0, index=df.index))))
    fcf_pos_w = (df["free_cash_flow_cr"] > 0).astype(float) * 100.0
    cash_score = (0.15 * fcf_cagr_w) + (0.10 * cfo_pat_w) + (0.05 * fcf_pos_w)

    rev_cagr_w = min_max_scale(winsorize_series(df["revenue_cagr_5yr"]))
    pat_cagr_w = min_max_scale(winsorize_series(df["pat_cagr_5yr"]))
    growth_score = (0.10 * rev_cagr_w) + (0.10 * pat_cagr_w)

    de_inv = min_max_scale(winsorize_series(df["debt_to_equity"]))
    de_score = 100.0 - de_inv
    icr_w = min_max_scale(winsorize_series(df["interest_coverage"].fillna(100.0)))
    lev_score = (0.10 * de_score) + (0.05 * icr_w)

    df["composite_quality_score"] = (prof_score + cash_score + growth_score + lev_score).round(2)
    
    if "broad_sector" in df.columns:
        df["sector_composite_score"] = df.groupby("broad_sector")["composite_quality_score"].transform(
            lambda x: min_max_scale(x).round(2)
        )
    else:
        df["sector_composite_score"] = df["composite_quality_score"]
        
    return df

def apply_screener_filters(df: pd.DataFrame, criteria: Dict[str, Any]) -> pd.DataFrame:
    filtered_df = df.copy()
    
    for metric, threshold in criteria.items():
        if threshold is None:
            continue
            
        if metric == "debt_to_equity_max":
            is_financials = filtered_df["broad_sector"].astype(str).str.strip().str.lower() == "financials"
            cond = (filtered_df["debt_to_equity"] <= threshold) | is_financials
            filtered_df = filtered_df[cond]
            
        elif metric == "interest_coverage_min":
            is_debt_free = filtered_df["icr_label"] == "Debt Free"
            cond = (filtered_df["interest_coverage"] >= threshold) | is_debt_free
            filtered_df = filtered_df[cond]
            
        elif metric.endswith("_min"):
            col_name = metric.replace("_min", "")
            if col_name in filtered_df.columns:
                filtered_df = filtered_df[filtered_df[col_name] >= threshold]
                
        elif metric.endswith("_max"):
            col_name = metric.replace("_max", "")
            if col_name in filtered_df.columns:
                filtered_df = filtered_df[filtered_df[col_name] <= threshold]
                
    filtered_df = compute_composite_quality_score(filtered_df)
    return filtered_df.sort_values(by="composite_quality_score", ascending=False)