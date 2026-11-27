import streamlit as st

# Set Streamlit page configuration (wide layout, sidebar expanded)
st.set_page_config(
    page_title="Nifty 100 Analytics",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 Nifty 100 Financial Intelligence Platform")
st.markdown("Welcome to the Sprint 4 Financial Intelligence Dashboard. Use the sidebar to navigate between screens.")

st.sidebar.markdown("### 📌 Navigation")
st.sidebar.info("Select a page from the sidebar menu above.")

# Welcome Banner & Overview
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("Platform Modules")
    st.markdown("""
    - **01 Home Screen**: Overview KPIs, sector allocation, and top quality stocks.
    - **02 Company Profile**: Comprehensive financial profile and 10-year trend visualizer.
    - **03 Screener**: Multi-metric filtering with presets and CSV exports.
    - **04 Peer Comparison**: Radar charts and side-by-side metric benchmarking.
    - **05 Trend Analysis**: Multi-metric historical overlays with YoY changes.
    - **06 Sector Analysis**: Interactive sector bubble charts and median benchmarks.
    - **07 Capital Allocation**: Company groupings by capital deployment strategies.
    - **08 Annual Reports**: Direct links to official annual reports and filings.
    """)

with col2:
    st.success("✅ Application Loaded Successfully")
    st.markdown("**Status:** Ready on `localhost:8501`")