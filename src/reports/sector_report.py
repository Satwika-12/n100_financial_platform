import os
import re
import sqlite3
import numpy as np
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NIFTY_DB = "data/nifty100.db"
FINANCE_DB = "data/n100_finance.db"
CF_INTEL_XLSX = "output/cashflow_intelligence.xlsx"
OUT_DIR = "reports/sector"

NAVY = colors.HexColor("#0F2537")
SLATE = colors.HexColor("#1E3A5F")
LIGHT_BG = colors.HexColor("#F4F7FA")
ALT_ROW = colors.HexColor("#F9FBFD")
BORDER_GRAY = colors.HexColor("#CFD8DC")


def _clean_id(val) -> str:
    return str(val).strip().upper().replace(".NS", "").replace(".BO", "")


def _slugify(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", str(name).strip().lower()).strip("_")


def _fmt(val, suffix="", dec=1) -> str:
    if pd.isna(val):
        return "N/A"
    return f"{float(val):,.{dec}f}{suffix}"


def build_sector_pdf(sector_name: str, sec_df: pd.DataFrame, out_path: str):
    doc = SimpleDocTemplate(
        out_path,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=11 * mm,
        bottomMargin=11 * mm,
    )

    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("SecTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=colors.white, leading=17, wordWrap="CJK")
    sub_st = ParagraphStyle("SecSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CFD8DC"), leading=11, wordWrap="CJK")
    kpi_st = ParagraphStyle("KpiSt", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=NAVY, leading=11, wordWrap="CJK")
    th_st = ParagraphStyle("ThSt", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.8, textColor=colors.white, leading=10, wordWrap="CJK")
    td_st = ParagraphStyle("TdSt", parent=styles["Normal"], fontName="Helvetica", fontSize=7.6, textColor=colors.HexColor("#1A202C"), leading=10, wordWrap="CJK")
    td_bold = ParagraphStyle("TdBold", parent=td_st, fontName="Helvetica-Bold")

    story = []

    # Header
    hdr = Table(
        [[
            Paragraph(f"SECTOR REPORT: {sector_name.upper()}", title_st),
            Paragraph(f"Constituents: {len(sec_df)} Companies<br/>Nifty 100 Sector Intelligence", sub_st),
        ]],
        colWidths=[200 * mm, 73 * mm],
    )
    hdr.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), NAVY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(hdr)
    story.append(Spacer(1, 5 * mm))

    # Median KPI Summary Strip
    med_items = [
        ("Median 5Y Rev CAGR", _fmt(sec_df["revenue_cagr_5yr"].median(), "%")),
        ("Median 5Y PAT CAGR", _fmt(sec_df["pat_cagr_5yr"].median(), "%")),
        ("Median ROE", _fmt(sec_df["return_on_equity_pct"].median(), "%")),
        ("Median ROCE", _fmt(sec_df["roce_pct"].median(), "%")),
        ("Median OPM", _fmt(sec_df["operating_profit_margin_pct"].median(), "%")),
        ("Median D/E", _fmt(sec_df["debt_to_equity"].median(), "x", 2)),
    ]
    med_cells = [
        Paragraph(f"<font color='#546E7A'>{lbl}</font><br/><b><font size='10'>{val}</font></b>", kpi_st)
        for lbl, val in med_items
    ]
    med_tbl = Table([med_cells], colWidths=[45.5 * mm] * 6)
    med_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
            ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(med_tbl)
    story.append(Spacer(1, 5 * mm))

    # Company Comparison Table (Ticker + Company Name + 8 Metrics = 10 columns)
    headers = [
        Paragraph("Ticker", th_st),
        Paragraph("Company Name", th_st),
        Paragraph("Rev 5Y CAGR", th_st),
        Paragraph("PAT 5Y CAGR", th_st),
        Paragraph("ROE (%)", th_st),
        Paragraph("ROCE (%)", th_st),
        Paragraph("OPM (%)", th_st),
        Paragraph("D/E", th_st),
        Paragraph("Latest FCF (Cr)", th_st),
        Paragraph("Capital Allocation", th_st),
    ]
    rows = [headers]

    sec_df = sec_df.sort_values("company_id")
    for _, r in sec_df.iterrows():
        rows.append([
            Paragraph(str(r["company_id"]), td_bold),
            Paragraph(str(r["company_name"]), td_st),
            Paragraph(_fmt(r["revenue_cagr_5yr"], "%"), td_st),
            Paragraph(_fmt(r["pat_cagr_5yr"], "%"), td_st),
            Paragraph(_fmt(r["return_on_equity_pct"], "%"), td_st),
            Paragraph(_fmt(r["roce_pct"], "%"), td_st),
            Paragraph(_fmt(r["operating_profit_margin_pct"], "%"), td_st),
            Paragraph(_fmt(r["debt_to_equity"], "x", 2), td_st),
            Paragraph(_fmt(r["free_cash_flow_cr"], "", 0), td_st),
            Paragraph(str(r["capital_allocation_label"]), td_st),
        ])

    col_w = [24 * mm, 52 * mm, 21 * mm, 21 * mm, 19 * mm, 19 * mm, 19 * mm, 16 * mm, 25 * mm, 57 * mm]
    comp_tbl = Table(rows, colWidths=col_w, repeatRows=1)

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), SLATE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, i), (-1, i), ALT_ROW))

    comp_tbl.setStyle(TableStyle(style_cmds))
    story.append(comp_tbl)

    doc.build(story)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    c1 = sqlite3.connect(NIFTY_DB)
    companies = pd.read_sql_query("SELECT company_id, company_name FROM companies", c1)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector FROM sectors", c1)
    c1.close()

    c2 = sqlite3.connect(FINANCE_DB)
    ratios = pd.read_sql_query("SELECT * FROM financial_ratios", c2)
    c2.close()

    cf_intel = pd.read_excel(CF_INTEL_XLSX, sheet_name="CashFlow_Intelligence") if os.path.exists(CF_INTEL_XLSX) else pd.DataFrame()

    for df in [companies, sectors, ratios, cf_intel]:
        if not df.empty and "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(_clean_id)

    ratios["year_num"] = ratios["year"].astype(str).str.extract(r"(\d{4})").astype(float)
    latest_rat = ratios.sort_values(["company_id", "year_num"]).groupby("company_id", as_index=False).last()

    merged = companies.drop_duplicates("company_id").merge(sectors.drop_duplicates("company_id"), on="company_id", how="left")
    merged = merged.merge(latest_rat, on="company_id", how="left")
    if not cf_intel.empty:
        merged = merged.merge(cf_intel[["company_id", "capital_allocation_label"]], on="company_id", how="left")
    else:
        merged["capital_allocation_label"] = "Balanced Compounder"

    merged["broad_sector"] = merged["broad_sector"].fillna("Other")
    merged["capital_allocation_label"] = merged["capital_allocation_label"].fillna("Balanced Compounder")

    count = 0
    for sector_name, sec_df in merged.groupby("broad_sector"):
        slug = _slugify(sector_name)
        out_path = os.path.join(OUT_DIR, f"{slug}_report.pdf")
        build_sector_pdf(sector_name, sec_df, out_path)
        count += 1

    print(f"[Day 34] Generated {count} sector PDF reports in '{OUT_DIR}/'")


if __name__ == "__main__":
    main()