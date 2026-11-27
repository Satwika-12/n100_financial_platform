# N100 Financial Intelligence Platform

End-to-end equity research, multi-factor screening, KMeans clustering, PDF tearsheet generation, and FastAPI REST service for 92 Nifty 100 companies.

## Key Modules
- `data/nifty100.db` — SQLite relational database across 10 core tables
- `src/analytics/` — Ratios, CAGR, cashflow KPIs, peer percentiles, and KMeans clustering
- `src/screener/` — Multi-factor screening engine
- `src/api/` — 16 FastAPI REST endpoints
- `src/dashboard/` & `pages/` — 8-screen Streamlit dashboard
- `tests/` — Automated pytest suite (`92` passing tests)
- `docs/` — OpenAPI spec, Postman collection, `analyst_guide.pdf`, and `acceptance_checklist.pdf`
