"""14 unit tests — one per Data Quality rule verifying exact rule_id and severity."""

import pandas as pd
import pytest
from src.dq.rules import evaluate_dq_rules


def _base_valid_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "company_id": "TCS",
                "year_num": 2024,
                "sales": 240000.0,
                "total_assets": 140000.0,
                "total_liabilities": 140000.0,
                "equity_capital": 360.0,
                "borrowings": 1200.0,
                "debt_to_equity": 0.02,
                "return_on_equity_pct": 48.0,
                "opm_percentage": 26.0,
                "broad_sector": "IT",
                "interest": 600.0,
                "operating_activity": 45000.0,
            }
        ]
    )


@pytest.mark.parametrize(
    "mutator,expected_rule,expected_severity",
    [
        (lambda df: df.assign(company_id=""), "DQ-01", "CRITICAL"),
        (lambda df: df.assign(year_num=1800), "DQ-02", "CRITICAL"),
        (lambda df: df.assign(sales=-500.0), "DQ-03", "HIGH"),
        (lambda df: df.assign(total_assets=150000.0), "DQ-04", "CRITICAL"),
        (lambda df: df.assign(total_assets=0.0, total_liabilities=0.0), "DQ-05", "HIGH"),
        (lambda df: df.assign(equity_capital=-10.0), "DQ-06", "HIGH"),
        (lambda df: df.assign(borrowings=-50.0), "DQ-07", "MEDIUM"),
        (lambda df: df.assign(debt_to_equity=6.5, broad_sector="Industrials"), "DQ-08", "HIGH"),
        (lambda df: df.assign(return_on_equity_pct=250.0), "DQ-09", "MEDIUM"),
        (lambda df: df.assign(opm_percentage=125.0), "DQ-10", "MEDIUM"),
        (lambda df: df.assign(broad_sector=""), "DQ-11", "HIGH"),
        (lambda df: df.assign(interest=-25.0), "DQ-12", "LOW"),
        (lambda df: df.assign(operating_activity=None), "DQ-13", "MEDIUM"),
        (lambda df: pd.concat([df, df], ignore_index=True), "DQ-14", "CRITICAL"),
    ],
)
def test_dq_rule_violation(mutator, expected_rule, expected_severity):
    """Verify each DQ rule triggers on its targeted violation with exact rule_id and severity."""
    df_bad = mutator(_base_valid_df())
    violations = evaluate_dq_rules(df_bad)
    matched = [v for v in violations if v["rule_id"] == expected_rule]
    assert len(matched) >= 1
    assert matched[0]["severity"] == expected_severity
