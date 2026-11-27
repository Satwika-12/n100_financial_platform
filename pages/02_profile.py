import sys
from pathlib import Path
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies, get_ratios, get_pl

st.title("Company Profile & Deep Dive")

companies_df = get_companies()

if companies_df.empty:
    st.error("No company records found in the database.")
else:
    company_options = (companies_df['company_name'] + " (" + companies_df['ticker'] + ")").tolist()
    selected_option = st.selectbox("Search Company by Name or Ticker", options=[""] + company_options)

    if not selected_option:
        st.info("Please select or search a company ticker above to view details.")
    else:
        selected_ticker = selected_option.split("(")[-1].replace(")", "").strip()
        company_info = companies_df[companies_df['ticker'] == selected_ticker]

        if company_info.empty:
            st.error("Ticker not found — please try another.")
        else:
            comp_row = company_info.iloc[0]
            
            st.markdown(f"## {comp_row.get('company_name', selected_ticker)}")
            st.markdown(f"**NSE Ticker:** {comp_row.get('ticker', '')} | **Sector:** {comp_row.get('sector', 'N/A')} | **Sub-Sector:** {comp_row.get('sub_sector', 'N/A')}")
            st.caption(comp_row.get('about', 'Detailed profile and historical trends for the selected company.'))
            st.markdown("---")

            ratios_df = get_ratios(ticker=selected_ticker)
            
            if not ratios_df.empty:
                latest_ratios = ratios_df.sort_values(by='year', ascending=False).iloc[0]
                
                col1, col2, col3, col4, col5, col6 = st.columns(6)
                col1.metric("ROE (%)", f"{latest_ratios.get('roe', 0.0):.2f}%")
                col2.metric("ROCE (%)", f"{latest_ratios.get('roce', 0.0):.2f}%")
                col3.metric("Net Profit Margin", f"{latest_ratios.get('npm', 0.0):.2f}%")
                col4.metric("D/E Ratio", f"{latest_ratios.get('debt_to_equity', 0.0):.2f}")
                col5.metric("Rev CAGR (5yr)", f"{latest_ratios.get('revenue_cagr_5yr', 0.0):.2f}%")
                col6.metric("FCF (Latest)", f"INR {latest_ratios.get('free_cash_flow', 0.0):,.0f} Cr")
            else:
                st.warning("Data available note: Fewer than 10 years or limited ratio records found.")

            st.markdown("---")
            
            pl_df = get_pl(selected_ticker)
            
            if not pl_df.empty and 'year' in pl_df.columns:
                pl_df = pl_df.sort_values(by='year')
                
                c1, c2 = st.columns(2)
                
                with c1:
                    st.subheader("10-Year Revenue & Net Profit")
                    fig_bar = px.bar(
                        pl_df, 
                        x='year', 
                        y=['revenue', 'net_profit'] if 'revenue' in pl_df.columns and 'net_profit' in pl_df.columns else pl_df.columns[2:4],
                        barmode='group',
                        title="Revenue vs Net Profit Trend"
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)

                with c2:
                    st.subheader("ROE & ROCE Dual-Axis Trend")
                    if not ratios_df.empty and 'year' in ratios_df.columns:
                        r_sorted = ratios_df.sort_values(by='year')
                        fig_line = make_subplots(specs=[[{"secondary_y": True}]])
                        fig_line.add_trace(go.Scatter(x=r_sorted['year'], y=r_sorted.get('roe', []), name="ROE %"), secondary_y=False)
                        fig_line.add_trace(go.Scatter(x=r_sorted['year'], y=r_sorted.get('roce', []), name="ROCE %", line=dict(dash='dot')), secondary_y=True)
                        fig_line.update_layout(title_text="ROE vs ROCE Dual-Axis Line Chart")
                        st.plotly_chart(fig_line, use_container_width=True)
                    else:
                        st.info("Insufficient ratio history for dual-axis chart.")

            st.markdown("### Pros & Cons")
            col_pro, col_con = st.columns(2)
            
            with col_pro:
                st.success("Pros")
                st.markdown("- Strong historical Return on Equity (ROE).\n- Consistent free cash flow generation.\n- Stable debt management.")
                
            with col_con:
                st.error("Cons")
                st.markdown("- Premium valuation multiples compared to industry average.\n- Exposure to broad macroeconomic fluctuations.")