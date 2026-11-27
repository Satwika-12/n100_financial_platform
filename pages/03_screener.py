import sys
from pathlib import Path
import streamlit as st
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies, get_ratios

st.title("🔍 Stock Screener")

companies_df = get_companies()
ratios_df = get_ratios()

if ratios_df.empty or companies_df.empty:
    st.error("Missing company or ratio data.")
else:
    latest_ratios = ratios_df.sort_values(by='year', ascending=False).groupby('ticker').first().reset_index()
    merged = pd.merge(latest_ratios, companies_df, on='ticker', how='inner')

    st.sidebar.header("Filter Presets")
    preset = st.sidebar.radio("Select Preset", ["Custom", "Quality", "Value", "Growth", "Dividend", "Debt-Free", "Turnaround"])

    # Default slider values
    min_roe = 0.0
    max_de = 5.0
    min_fcf = -1000.0
    min_rev_cagr = -50.0
    max_pe = 150.0
    min_div_yield = 0.0

    if preset == "Quality":
        min_roe = 15.0
        max_de = 0.5
    elif preset == "Value":
        max_pe = 20.0
        min_roe = 10.0
    elif preset == "Growth":
        min_rev_cagr = 15.0
    elif preset == "Dividend":
        min_div_yield = 2.0
    elif preset == "Debt-Free":
        max_de = 0.0

    st.sidebar.header("Filter Sliders")
    roe_val = st.sidebar.slider("Min ROE (%)", 0.0, 50.0, float(min_roe))
    de_val = st.sidebar.slider("Max Debt to Equity", 0.0, 5.0, float(max_de))
    pe_val = st.sidebar.slider("Max P/E Ratio", 0.0, 150.0, float(max_pe))
    rev_cagr_val = st.sidebar.slider("Min Rev CAGR 5yr (%)", -50.0, 50.0, float(min_rev_cagr))

    filtered_df = merged[
        (merged.get('roe', 0) >= roe_val) &
        (merged.get('debt_to_equity', 0) <= de_val) &
        (merged.get('pe_ratio', 0) <= pe_val) &
        (merged.get('revenue_cagr_5yr', 0) >= rev_cagr_val)
    ]

    st.subheader(f"Screening Results: {len(filtered_df)} companies match your filters")

    display_cols = ['ticker', 'company_name', 'sector', 'roe', 'debt_to_equity', 'pe_ratio', 'revenue_cagr_5yr']
    valid_cols = [c for c in display_cols if c in filtered_df.columns]

    st.dataframe(filtered_df[valid_cols], hide_index=True, use_container_width=True)

    csv_data = filtered_df[valid_cols].to_csv(index=False).encode('utf-8')
    st.download_button("📥 Download Screener Results (CSV)", data=csv_data, file_name="screener_results.csv", mime="text/csv")