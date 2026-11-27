import sys
from pathlib import Path
import streamlit as st
import plotly.express as px
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies

st.title("Capital Allocation Treemap")

companies_df = get_companies()

if companies_df.empty:
    st.error("No company records found.")
else:
    if 'capital_allocation_pattern' not in companies_df.columns:
        companies_df['capital_allocation_pattern'] = 'Balanced Growth'

    fig = px.treemap(
        companies_df,
        path=['capital_allocation_pattern', 'sector', 'company_name'],
        title="92 Companies Grouped by Capital Allocation Patterns"
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(companies_df[['ticker', 'company_name', 'sector', 'capital_allocation_pattern']], hide_index=True)