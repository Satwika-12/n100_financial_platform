"""20 unit tests for normalize_year() covering standard, fiscal, and edge cases."""

from datetime import datetime, date
import numpy as np
import pandas as pd
import pytest
from src.etl.normalise import normalize_year


@pytest.mark.parametrize(
    "raw_input,expected",
    [
        ("2024-03", "2024-03"),
        ("2023-12", "2023-12"),
        ("2024/03", "2024-03"),
        ("2024-3", "2024-03"),
        ("2024-03-31", "2024-03"),
        ("2022/12/31", "2022-12"),
        ("2024", "2024-03"),
        (2024, "2024-03"),
        (2020.0, "2020-03"),
        ("Mar 2024", "2024-03"),
        ("March 2024", "2024-03"),
        ("Mar-24", "2024-03"),
        ("Dec-2023", "2023-12"),
        ("FY24", "2024-03"),
        ("FY2024", "2024-03"),
        ("FY 2023-24", "2023-03"),
        (datetime(2024, 3, 31), "2024-03"),
        (date(2023, 6, 30), "2023-06"),
        (pd.Timestamp("2025-03-31"), "2025-03"),
        ("  2024-03  ", "2024-03"),
    ],
)
def test_normalize_year_valid_variants(raw_input, expected):
    """Verify normalize_year converts all valid date and fiscal formats to YYYY-MM."""
    assert normalize_year(raw_input) == expected


@pytest.mark.parametrize("invalid_input", [None, np.nan, "", "TTM", "N/A", "2024-13", "1850", "invalid"])
def test_normalize_year_invalid_and_edge_cases(invalid_input):
    """Verify normalize_year safely returns None for nulls, TTM, and malformed inputs."""
    assert normalize_year(invalid_input) is None
