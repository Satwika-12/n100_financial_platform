import sys
from pathlib import Path
import streamlit as st
import plotly.express as px
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies, get_ratios, get_sectors

st.title("Sector Analysis & Bubble Map")

sectors = get_sectors()
if not sectors:
    st.error("No sectors found.")
else:
    selected_sector = st.selectbox("Select Broad Sector", options=sectors)
    companies_df = get_companies()
    ratios_df = get_ratios()

    latest_ratios = ratios_df.sort_values(by='year', ascending=False).groupby('ticker').first().reset_index()
    merged = pd.merge(companies_df, latest_ratios, on='ticker', how='inner')
    sector_data = merged[merged['sector'] == selected_sector]

    if not sector_data.empty:
        st.subheader(f"Bubble Chart: {selected_sector}")
        
        y_col = 'roe' if 'roe' in sector_data.columns else sector_data.columns[3]
        x_col = 'revenue_cagr_5yr' if 'revenue_cagr_5yr' in sector_data.columns else sector_data.columns[4]

        fig = px.scatter(
            sector_data,
            x=x_col,
            y=y_col,
            color='sub_sector' if 'sub_sector' in sector_data.columns else None,
            hover_name='company_name',
            title=f"Companies in {selected_sector}"
        )
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Sector Median Key Metrics")
        median_df = sector_data[[y_col, x_col]].median().reset_index()
        median_df.columns = ['Metric', 'Median Value']
        st.dataframe(median_df, hide_index=True)