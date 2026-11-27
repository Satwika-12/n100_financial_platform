import sys
from pathlib import Path
import streamlit as st
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies

st.title("Annual Reports & Filings Hub")

companies_df = get_companies()

if companies_df.empty:
    st.error("No company records available.")
else:
    company_options = (companies_df['company_name'] + " (" + companies_df['ticker'] + ")").tolist()
    selected_option = st.selectbox("Select Company for Filings", options=[""] + company_options)

    if selected_option:
        selected_ticker = selected_option.split("(")[-1].replace(")", "").strip()
        st.subheader(f"Available Financial Reports — {selected_ticker}")

        years = [2024, 2023, 2022, 2021, 2020]
        report_data = []

        for yr in years:
            bse_url = f"https://www.bseindia.com/bseplus/AnnualReport/{selected_ticker}_{yr}.pdf"
            report_data.append({
                "Financial Year": f"FY {yr}",
                "Status": "Available",
                "Direct BSE Link": bse_url
            })

        df_reports = pd.DataFrame(report_data)
        st.data_editor(
            df_reports,
            column_config={
                "Direct BSE Link": st.column_config.LinkColumn("Download / View BSE Report")
            },
            hide_index=True,
            use_container_width=True
        )