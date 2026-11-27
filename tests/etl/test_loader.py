"""10 unit tests verifying loader row counts and column names across all 10 core tables."""

import pytest
from src.etl.loader import load_table_dataframe


@pytest.mark.parametrize(
    "table_name,min_rows,required_cols",
    [
        ("companies", 92, ["company_id", "company_name", "roe_percentage", "roce_percentage"]),
        ("profitandloss", 1000, ["company_id", "year", "sales", "operating_profit", "net_profit"]),
        ("balancesheet", 1000, ["company_id", "year", "equity_capital", "reserves", "borrowings", "total_assets"]),
        ("cashflow", 1000, ["company_id", "year", "operating_activity", "investing_activity", "financing_activity"]),
        ("peer_groups", 50, ["peer_group_name", "company_id", "is_benchmark"]),
        ("sectors", 92, ["company_id", "broad_sector", "sub_sector", "market_cap_category"]),
        ("stock_prices", 5000, ["company_id", "date", "open_price", "close_price", "volume"]),
        ("prosandcons", 10, []),
        ("analysis", 10, []),
        ("documents", 1000, []),
    ],
)
def test_loader_table_counts_and_columns(table_name, min_rows, required_cols):
    """Verify each loaded SQLite table meets row count and schema expectations."""
    df = load_table_dataframe(table_name)
    assert len(df) >= min_rows
    for col in required_cols:
        assert col in df.columns
