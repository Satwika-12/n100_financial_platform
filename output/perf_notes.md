# Performance & Load Testing Notes (Day 43)

## 1. SQLite Index Optimization
Applied 7 composite and lookup indexes on `company_id`, `year`, and `date` columns across `profitandloss`, `balancesheet`, `cashflow`, `financial_ratios`, `stock_prices`, `sectors`, and `peer_groups`.

## 2. Concurrent Screener API Load Test (10 Workers)
- Total wall-clock time for 10 concurrent requests: **0.401 s** (Target: < 10.0 s — PASS)
- Per-request latency (ms): [342.48, 329.79, 388.79, 336.98, 389.9, 388.49, 366.9, 382.97, 381.22, 329.28]
- Average per-request latency: **363.68 ms**

## 3. Company Profile Endpoint Latency (5 Tickers)
- `TCS`: **22.38 ms** (Target: < 3000 ms — PASS)
- `RELIANCE`: **16.91 ms** (Target: < 3000 ms — PASS)
- `INFY`: **18.3 ms** (Target: < 3000 ms — PASS)
- `HDFCBANK`: **19.45 ms** (Target: < 3000 ms — PASS)
- `ITC`: **23.01 ms** (Target: < 3000 ms — PASS)