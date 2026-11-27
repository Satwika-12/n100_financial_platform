import sys
from pathlib import Path
import streamlit as st
import plotly.graph_objects as go
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))
from src.dashboard.utils.db import get_companies, get_ratios, get_sectors

st.title("Peer Comparison & Radar Analysis")

sectors = get_sectors()

if not sectors:
    st.error("No sectors found.")
else:
    selected_sector = st.selectbox("Select Peer Group Sector", options=sectors)
    companies_df = get_companies()
    sector_companies = companies_df[companies_df['sector'] == selected_sector]

    if sector_companies.empty:
        st.warning("No companies found in this sector.")
    else:
        st.markdown(f"### Benchmarking Companies in {selected_sector}")
        
        tickers = sector_companies['ticker'].tolist()
        ratios_df = get_ratios()
        latest_ratios = ratios_df[ratios_df['ticker'].isin(tickers)].sort_values(by='year', ascending=False).groupby('ticker').first().reset_index()
        
        merged_peers = pd.merge(sector_companies, latest_ratios, on='ticker', how='inner')
        
        target_ticker = st.selectbox("Select Target Company to Benchmark", options=tickers)
        
        # Radar Chart
        metrics = ['roe', 'roce', 'npm', 'revenue_cagr_5yr']
        valid_metrics = [m for m in metrics if m in merged_peers.columns]
        
        if valid_metrics and not merged_peers.empty:
            avg_metrics = merged_peers[valid_metrics].mean().tolist()
            target_data = merged_peers[merged_peers['ticker'] == target_ticker]
            
            if not target_data.empty:
                target_metrics = target_data[valid_metrics].iloc[0].tolist()
                
                fig = go.Figure()
                fig.add_trace(go.Scatterpolar(r=target_metrics, theta=valid_metrics, fill='toself', name=target_ticker))
                fig.add_trace(go.Scatterpolar(r=avg_metrics, theta=valid_metrics, fill='toself', name="Peer Average"))
                fig.update_layout(polar=dict(radialaxis=dict(visible=True)), showlegend=True, title=f"{target_ticker} vs Peer Group Average")
                
                st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("### Side-by-Side Peer Metrics Table")
        st.dataframe(merged_peers, hide_index=True, use_container_width=True)