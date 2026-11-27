import sys
from pathlib import Path
import streamlit as st
import plotly.express as px
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies, get_ratios

st.title("📈 Multi-Metric Trend Analysis")

companies_df = get_companies()
ratios_df = get_ratios()

if companies_df.empty or ratios_df.empty:
    st.error("Missing company or historical ratio data.")
else:
    company_options = (companies_df['company_name'] + " (" + companies_df['ticker'] + ")").tolist()
    selected_option = st.selectbox("Search Company", options=[""] + company_options)

    if selected_option:
        selected_ticker = selected_option.split("(")[-1].replace(")", "").strip()
        comp_ratios = ratios_df[ratios_df['ticker'] == selected_ticker].sort_values(by='year')

        metric_cols = [c for c in ['roe', 'roce', 'npm', 'pe_ratio', 'debt_to_equity'] if c in comp_ratios.columns]
        selected_metrics = st.multiselect("Select Metrics to Overlay (Max 3)", options=metric_cols, default=metric_cols[:2], max_selections=3)

        if selected_metrics and not comp_ratios.empty:
            fig = px.line(
                comp_ratios,
                x='year',
                y=selected_metrics,
                markers=True,
                title=f"10-Year Trend Analysis for {selected_ticker}"
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(comp_ratios[['year'] + selected_metrics], hide_index=True)