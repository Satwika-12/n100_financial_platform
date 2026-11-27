"""Date and fiscal period normalization utilities for ETL pipelines."""

import re
from datetime import datetime, date
import pandas as pd


def normalize_year(value) -> str | None:
    """Normalize diverse year or fiscal period representations into YYYY-MM format."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    if isinstance(value, (datetime, date, pd.Timestamp)):
        return f"{value.year:04d}-{value.month:02d}"

    if isinstance(value, (int, float)):
        yr = int(value)
        if 1900 <= yr <= 2100:
            return f"{yr:04d}-03"
        return None

    text = str(value).strip()
    if not text or text.lower() in {"na", "n/a", "nan", "none", "null", "-", "ttm"}:
        return None

    # Already YYYY-MM
    m_ym = re.match(r"^(\d{4})[-/](\d{1,2})$", text)
    if m_ym:
        yr, mo = int(m_ym.group(1)), int(m_ym.group(2))
        if 1900 <= yr <= 2100 and 1 <= mo <= 12:
            return f"{yr:04d}-{mo:02d}"
        return None

    # YYYY-MM-DD or YYYY/MM/DD
    m_ymd = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", text)
    if m_ymd:
        yr, mo, dy = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        if 1900 <= yr <= 2100 and 1 <= mo <= 12 and 1 <= dy <= 31:
            return f"{yr:04d}-{mo:02d}"
        return None

    # Pure 4-digit year string
    if re.match(r"^\d{4}$", text):
        yr = int(text)
        if 1900 <= yr <= 2100:
            return f"{yr:04d}-03"
        return None

    # Month Name + Year e.g. "Mar 2024", "March 2024", "Mar-24", "Dec-2023"
    months = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
        "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    }
    m_mon = re.match(r"^([A-Za-z]+)[\s\-/]+(\d{2,4})$", text)
    if m_mon:
        mon_key = m_mon.group(1).lower()
        yr_raw = int(m_mon.group(2))
        yr = 2000 + yr_raw if yr_raw < 100 else yr_raw
        if mon_key in months and 1900 <= yr <= 2100:
            return f"{yr:04d}-{months[mon_key]:02d}"

    # Fiscal year notation e.g. "FY24", "FY2024", "FY 2023-24"
    m_fy = re.match(r"^fy\s*(\d{2,4})(?:-\d{2,4})?$", text, flags=re.IGNORECASE)
    if m_fy:
        yr_raw = int(m_fy.group(1))
        yr = 2000 + yr_raw if yr_raw < 100 else yr_raw
        if 1900 <= yr <= 2100:
            return f"{yr:04d}-03"

    return None
