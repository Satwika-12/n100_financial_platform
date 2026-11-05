import unittest
import pandas as pd
from src.screener.engine import apply_screener_filters, compute_composite_quality_score
from src.analytics.peer import compute_peer_percentiles

class TestSprint3DataQuality(unittest.TestCase):

    def setUp(self):
        self.sample_df = pd.DataFrame([
            {
                "company_id": "COMP_001", "year": 2026, "sales": 10000.0,
                "return_on_equity_pct": 20.0, "roce_pct": 22.0, "net_profit_margin_pct": 15.0,
                "debt_to_equity": 0.5, "free_cash_flow_cr": 500.0, "revenue_cagr_5yr": 12.0,
                "pat_cagr_5yr": 15.0, "eps_cagr_5yr": 14.0, "interest_coverage": 10.0,
                "asset_turnover": 1.2, "broad_sector": "IT", "icr_label": None
            },
            {
                "company_id": "COMP_002", "year": 2026, "sales": 4000.0,
                "return_on_equity_pct": 8.0, "roce_pct": 9.0, "net_profit_margin_pct": 5.0,
                "debt_to_equity": 6.0, "free_cash_flow_cr": -100.0, "revenue_cagr_5yr": 4.0,
                "pat_cagr_5yr": 3.0, "eps_cagr_5yr": 2.0, "interest_coverage": 1.1,
                "asset_turnover": 0.5, "broad_sector": "Financials", "icr_label": "Debt Free"
            }
        ])

    def test_composite_score_range(self):
        res = compute_composite_quality_score(self.sample_df)
        self.assertTrue((res["composite_quality_score"] >= 0).all())
        self.assertTrue((res["composite_quality_score"] <= 100).all())

    def test_financials_de_carveout(self):
        criteria = {"debt_to_equity_max": 1.0}
        res = apply_screener_filters(self.sample_df, criteria)
        self.assertIn("COMP_002", res["company_id"].values)

    def test_peer_percentile_ranking(self):
        peer_df = pd.DataFrame([
            {"company_id": "COMP_001", "peer_group_name": "IT Services"},
            {"company_id": "COMP_002", "peer_group_name": "IT Services"}
        ])
        percentiles = compute_peer_percentiles(self.sample_df, peer_df)
        roe_rank_1 = percentiles[(percentiles["company_id"] == "COMP_001") & (percentiles["metric"] == "return_on_equity_pct")]["percentile_rank"].values[0]
        self.assertEqual(roe_rank_1, 100.0)

if __name__ == "__main__":
    unittest.main()