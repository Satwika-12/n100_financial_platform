import os
import sqlite3
import numpy as np
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NIFTY_DB = "data/nifty100.db"
FINANCE_DB = "data/n100_finance.db"
CF_INTEL_XLSX = "output/cashflow_intelligence.xlsx"
PROS_CONS_CSV = "output/pros_cons_generated.csv"
OUT_DIR = "reports/portfolio"
OUT_PDF = os.path.join(OUT_DIR, "portfolio_summary.pdf")

NAVY = colors.HexColor("#0F2537")
SLATE = colors.HexColor("#1E3A5F")
LIGHT_BG = colors.HexColor("#F4F7FA")
BORDER_GRAY = colors.HexColor("#CFD8DC")


def _clean_id(val) -> str:
    return str(val).strip().upper().replace(".NS", "").replace(".BO", "")


def _fmt(val, suffix="", dec=1) -> str:
    if pd.isna(val):
        return "N/A"
    return f"{float(val):,.{dec}f}{suffix}"


def _trend_arrow(curr, prev, higher_is_better=True) -> str:
    """▲ if improved >2%, ▼ if declined >2%, ► if flat within ±2%."""
    if pd.isna(curr) or pd.isna(prev) or prev == 0:
        return "<font color='#546E7A'>&#9658; N/A</font>"
    pct_chg = ((float(curr) - float(prev)) / abs(float(prev))) * 100.0
    if abs(pct_chg) <= 2.0:
        return f"<font color='#546E7A'>&#9658; Flat ({pct_chg:+.1f}%)</font>"
    improved = (pct_chg > 2.0) if higher_is_better else (pct_chg < -2.0)
    if improved:
        return f"<font color='#1B5E20'>&#9650; Improved ({pct_chg:+.1f}%)</font>"
    return f"<font color='#B71C1C'>&#9660; Declined ({pct_chg:+.1f}%)</font>"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    c1 = sqlite3.connect(NIFTY_DB)
    companies = pd.read_sql_query("SELECT company_id, company_name, about_company FROM companies", c1)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector, sub_sector FROM sectors", c1)
    pnl = pd.read_sql_query("SELECT company_id, year, sales, net_profit FROM profitandloss", c1)
    c1.close()

    c2 = sqlite3.connect(FINANCE_DB)
    ratios = pd.read_sql_query("SELECT * FROM financial_ratios", c2)
    c2.close()

    cf_intel = pd.read_excel(CF_INTEL_XLSX, sheet_name="CashFlow_Intelligence") if os.path.exists(CF_INTEL_XLSX) else pd.DataFrame()
    pc_df = pd.read_csv(PROS_CONS_CSV) if os.path.exists(PROS_CONS_CSV) else pd.DataFrame()

    for df in [companies, sectors, pnl, ratios, cf_intel, pc_df]:
        if not df.empty and "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(_clean_id)

    for df in [pnl, ratios]:
        if not df.empty and "year" in df.columns:
            df["year_num"] = df["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    sector_map = sectors.drop_duplicates("company_id").set_index("company_id").to_dict(orient="index")
    cf_map = cf_intel.drop_duplicates("company_id").set_index("company_id").to_dict(orient="index") if not cf_intel.empty else {}

    doc = SimpleDocTemplate(
        OUT_PDF,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("PTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=colors.white, leading=17, wordWrap="CJK")
    sub_st = ParagraphStyle("PSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CFD8DC"), leading=11, wordWrap="CJK")
    sec_st = ParagraphStyle("PSec", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9.5, textColor=NAVY, leading=13, spaceBefore=4, spaceAfter=4, wordWrap="CJK")
    th_st = ParagraphStyle("PTh", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white, leading=11, wordWrap="CJK")
    td_st = ParagraphStyle("PTd", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#1A202C"), leading=11, wordWrap="CJK")
    td_bold = ParagraphStyle("PTdB", parent=td_st, fontName="Helvetica-Bold")
    body_st = ParagraphStyle("PBody", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#2D3748"), leading=12, wordWrap="CJK")

    story = []
    sorted_companies = companies.drop_duplicates("company_id").sort_values("company_id").reset_index(drop=True)

    for idx, comp in sorted_companies.iterrows():
        cid = comp["company_id"]
        cname = comp["company_name"] if pd.notna(comp["company_name"]) else cid
        sec_info = sector_map.get(cid, {})
        broad_sec = sec_info.get("broad_sector", "Unknown")
        sub_sec = sec_info.get("sub_sector", "")

        r_c = ratios[ratios["company_id"] == cid].sort_values("year_num")
        p_c = pnl[pnl["company_id"] == cid].sort_values("year_num")

        curr_r = r_c.iloc[-1] if len(r_c) >= 1 else pd.Series(dtype=float)
        prev_r = r_c.iloc[-2] if len(r_c) >= 2 else pd.Series(dtype=float)
        curr_p = p_c.iloc[-1] if len(p_c) >= 1 else pd.Series(dtype=float)
        prev_p = p_c.iloc[-2] if len(p_c) >= 2 else pd.Series(dtype=float)

        # Header Bar
        hdr = Table(
            [[
                Paragraph(f"{idx + 1}. {cname} ({cid})", title_st),
                Paragraph(f"Sector: {broad_sec}<br/>{sub_sec}", sub_st),
            ]],
            colWidths=[122 * mm, 60 * mm],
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

        # Top 6 KPIs + YoY Trend Arrows Table
        kpi_rows = [
            [
                Paragraph("Key Performance Metric", th_st),
                Paragraph("Latest Value", th_st),
                Paragraph("Prior Year", th_st),
                Paragraph("YoY Trend Signal (±2% Band)", th_st),
            ],
            [
                Paragraph("Revenue (INR Cr)", td_bold),
                Paragraph(_fmt(curr_p.get("sales"), "", 0), td_st),
                Paragraph(_fmt(prev_p.get("sales"), "", 0), td_st),
                Paragraph(_trend_arrow(curr_p.get("sales"), prev_p.get("sales"), True), td_st),
            ],
            [
                Paragraph("Net Profit (INR Cr)", td_bold),
                Paragraph(_fmt(curr_p.get("net_profit"), "", 0), td_st),
                Paragraph(_fmt(prev_p.get("net_profit"), "", 0), td_st),
                Paragraph(_trend_arrow(curr_p.get("net_profit"), prev_p.get("net_profit"), True), td_st),
            ],
            [
                Paragraph("Operating Profit Margin (%)", td_bold),
                Paragraph(_fmt(curr_r.get("operating_profit_margin_pct"), "%"), td_st),
                Paragraph(_fmt(prev_r.get("operating_profit_margin_pct"), "%"), td_st),
                Paragraph(_trend_arrow(curr_r.get("operating_profit_margin_pct"), prev_r.get("operating_profit_margin_pct"), True), td_st),
            ],
            [
                Paragraph("Return on Equity — ROE (%)", td_bold),
                Paragraph(_fmt(curr_r.get("return_on_equity_pct"), "%"), td_st),
                Paragraph(_fmt(prev_r.get("return_on_equity_pct"), "%"), td_st),
                Paragraph(_trend_arrow(curr_r.get("return_on_equity_pct"), prev_r.get("return_on_equity_pct"), True), td_st),
            ],
            [
                Paragraph("Return on Capital — ROCE (%)", td_bold),
                Paragraph(_fmt(curr_r.get("roce_pct"), "%"), td_st),
                Paragraph(_fmt(prev_r.get("roce_pct"), "%"), td_st),
                Paragraph(_trend_arrow(curr_r.get("roce_pct"), prev_r.get("roce_pct"), True), td_st),
            ],
            [
                Paragraph("Debt / Equity Ratio", td_bold),
                Paragraph(_fmt(curr_r.get("debt_to_equity"), "x", 2), td_st),
                Paragraph(_fmt(prev_r.get("debt_to_equity"), "x", 2), td_st),
                Paragraph(_trend_arrow(curr_r.get("debt_to_equity"), prev_r.get("debt_to_equity"), False), td_st),
            ],
        ]

        kpi_tbl = Table(kpi_rows, colWidths=[56 * mm, 36 * mm, 36 * mm, 54 * mm])
        kpi_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), SLATE),
                ("BACKGROUND", (0, 1), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ])
        )
        story.append(kpi_tbl)
        story.append(Spacer(1, 5 * mm))

        # Cash Flow & Capital Allocation Summary
        intel = cf_map.get(cid, {})
        story.append(Paragraph("CASH FLOW & CAPITAL ALLOCATION CLASSIFICATION", sec_st))
        cf_summary_tbl = Table(
            [[
                Paragraph(f"<b>Capital Allocation:</b><br/>{intel.get('capital_allocation_label', 'N/A')}", body_st),
                Paragraph(f"<b>CFO Quality:</b><br/>{intel.get('cfo_quality_label', 'N/A')} ({intel.get('cfo_quality_score', 'N/A')})", body_st),
                Paragraph(f"<b>CapEx Profile:</b><br/>{intel.get('capex_label', 'N/A')} ({intel.get('capex_intensity_pct', 'N/A')}%)", body_st),
            ]],
            colWidths=[60.6 * mm, 60.6 * mm, 60.6 * mm],
        )
        cf_summary_tbl.setStyle(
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
        story.append(cf_summary_tbl)
        story.append(Spacer(1, 5 * mm))

        # Top Pro & Top Con Snapshot
        c_pc = pc_df[pc_df["company_id"] == cid] if not pc_df.empty else pd.DataFrame()
        top_pro = c_pc[c_pc["type"] == "pro"]["text"].iloc[0] if not c_pc[c_pc["type"] == "pro"].empty else "Consistent Nifty 100 market presence."
        top_con = c_pc[c_pc["type"] == "con"]["text"].iloc[0] if not c_pc[c_pc["type"] == "con"].empty else "Sector cyclicality remains a monitorable."

        story.append(Paragraph("AUTOMATED NLP HIGHLIGHTS", sec_st))
        hl_tbl = Table(
            [
                [Paragraph(f"<font color='#1B5E20'><b>Primary Strength:</b></font> {top_pro}", body_st)],
                [Paragraph(f"<font color='#B71C1C'><b>Primary Risk:</b></font> {top_con}", body_st)],
            ],
            colWidths=[182 * mm],
        )
        hl_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(hl_tbl)

        if idx < len(sorted_companies) - 1:
            story.append(PageBreak())

    doc.build(story)
    print(f"[Day 35] Generated {len(sorted_companies)}-page Portfolio Summary PDF -> {OUT_PDF}")


if __name__ == "__main__":
    main()