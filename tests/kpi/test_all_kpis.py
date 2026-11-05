import unittest
from src.analytics.ratios import compute_profitability_ratios, compute_leverage_and_efficiency
from src.analytics.cagr import compute_cagr
from src.analytics.cashflow_kpis import compute_cashflow_kpis

class TestKPIEngine(unittest.TestCase):
    
    # -------------------------------------------------------------
    # Day 08 Tests: Profitability Ratios
    # -------------------------------------------------------------
    def test_profitability_normal_case(self):
        res = compute_profitability_ratios(1000, 150, 200, 500, 300, 100, 220, 1200)
        self.assertEqual(res["net_profit_margin_pct"], 15.0)
        self.assertEqual(res["operating_profit_margin_pct"], 20.0)
        self.assertEqual(res["return_on_equity_pct"], 18.75)
        self.assertEqual(res["return_on_assets_pct"], 12.5)

    def test_profitability_edge_cases(self):
        # Zero sales & Negative equity
        res_zero = compute_profitability_ratios(0, 100, 50, -100, 50, 20, 30, 500)
        self.assertIsNone(res_zero["net_profit_margin_pct"])
        self.assertIsNone(res_zero["operating_profit_margin_pct"])
        self.assertIsNone(res_zero["return_on_equity_pct"])
        
        # Zero total assets
        res_no_assets = compute_profitability_ratios(100, 10, 15, 50, 50, 0, 20, 0)
        self.assertIsNone(res_no_assets["return_on_assets_pct"])

    # -------------------------------------------------------------
    # Day 09 Tests: Leverage & Efficiency Ratios
    # -------------------------------------------------------------
    def test_leverage_debt_free(self):
        res = compute_leverage_and_efficiency(0, 100, 200, 50, 10, 0, 50, 500, 1000)
        self.assertEqual(res["debt_to_equity"], 0)
        self.assertIsNone(res["interest_coverage"])
        self.assertEqual(res["icr_label"], "Debt Free")

    def test_high_leverage_flag_and_sector_carveout(self):
        # Non-financial sector (Flag active)
        res_mfg = compute_leverage_and_efficiency(6000, 500, 500, 100, 10, 50, 0, 500, 1000, broad_sector="Manufacturing")
        self.assertTrue(res_mfg["high_leverage_flag"])

        # Financials sector (Flag suppressed)
        res_fin = compute_leverage_and_efficiency(6000, 500, 500, 100, 10, 50, 0, 500, 1000, broad_sector="Financials")
        self.assertFalse(res_fin["high_leverage_flag"])

    def test_icr_warning_flag(self):
        res = compute_leverage_and_efficiency(100, 50, 50, 10, 2, 10, 0, 500, 1000)
        self.assertTrue(res["icr_warning_flag"])

    # -------------------------------------------------------------
    # Day 10 Tests: CAGR Engine (All 6 Edge Cases)
    # -------------------------------------------------------------
    def test_cagr_edge_cases(self):
        # 1. Normal
        self.assertEqual(compute_cagr([100, 110, 121, 133.1], 3), (10.0, "NORMAL"))
        # 2. Turnaround
        self.assertEqual(compute_cagr([-50, 10, 20, 50], 3), (None, "TURNAROUND"))
        # 3. Decline to Loss
        self.assertEqual(compute_cagr([50, 20, -10], 2), (None, "DECLINE_TO_LOSS"))
        # 4. Both Negative
        self.assertEqual(compute_cagr([-100, -50, -20], 2), (None, "BOTH_NEGATIVE"))
        # 5. Zero Base
        self.assertEqual(compute_cagr([0, 10, 20], 2), (None, "ZERO_BASE"))
        # 6. Insufficient Data
        self.assertEqual(compute_cagr([100, 120], 3), (None, "INSUFFICIENT"))

    # -------------------------------------------------------------
    # Day 11 Tests: Cash Flow KPIs
    # -------------------------------------------------------------
    def test_cashflow_kpis(self):
        res = compute_cashflow_kpis(500, -200, -100, 1000, 300, [1.2, 1.1, 1.3])
        self.assertEqual(res["free_cash_flow"], 300)
        self.assertEqual(res["cfo_quality_score"], "High Quality")
        self.assertEqual(res["pattern_label"], "Shareholder Returns")

if __name__ == "__main__":
    unittest.main()