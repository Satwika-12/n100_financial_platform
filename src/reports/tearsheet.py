import io
import os
import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NIFTY_DB = "data/nifty100.db"
FINANCE_DB = "data/n100_finance.db"
PROS_CONS_CSV = "output/pros_cons_generated.csv"
CF_INTEL_XLSX = "output/cashflow_intelligence.xlsx"
OUT_DIR = "reports/tearsheets"
SKIPPED_CSV = "output/skipped_tearsheets.csv"

NAVY = colors.HexColor("#0F2537")
SLATE = colors.HexColor("#1E3A5F")
LIGHT_BG = colors.HexColor("#F4F7FA")
BORDER_GRAY = colors.HexColor("#D0D8E0")
GREEN_BG = colors.HexColor("#E8F5E9")
GREEN_TXT = colors.HexColor("#1B5E20")
RED_BG = colors.HexColor("#FFEBEE")
RED_TXT = colors.HexColor("#B71C1C")
BADGE_BG = colors.HexColor("#E3F2FD")
BADGE_TXT = colors.HexColor("#0D47A1")


def _clean_id(val) -> str:
    return str(val).strip().upper().replace(".NS", "").replace(".BO", "")


def _fmt_num(val, suffix="", decimals=1) -> str:
    if pd.isna(val):
        return "N/A"
    return f"{float(val):,.{decimals}f}{suffix}"


def _fig_to_image(fig, width_mm=180, height_mm=56) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=height_mm * mm)


def make_rev_pat_chart(pnl_c: pd.DataFrame) -> Image:
    df = pnl_c.tail(10).copy()
    years = df["year"].astype(str).tolist()
    sales = df["sales"].fillna(0).values
    pat = df["net_profit"].fillna(0).values

    x = np.arange(len(years))
    w = 0.38
    fig, ax = plt.subplots(figsize=(7.5, 2.3))
    ax.bar(x - w / 2, sales, width=w, color="#1E3A5F", label="Revenue (Cr)")
    ax.bar(x + w / 2, pat, width=w, color="#2E8B57", label="Net Profit (Cr)")
    ax.set_title("10-Year Revenue & Net Profit Trend (INR Cr)", fontsize=9.5, fontweight="bold", color="#0F2537")
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=7.5, rotation=20)
    ax.tick_params(axis="y", labelsize=7.5)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return _fig_to_image(fig, width_mm=182, height_mm=54)


def make_roe_roce_chart(rat_c: pd.DataFrame) -> Image:
    df = rat_c.tail(10).copy()
    years = df["year"].astype(str).tolist()
    roe = df["return_on_equity_pct"].values if "return_on_equity_pct" in df.columns else np.zeros(len(df))
    roce = df["roce_pct"].values if "roce_pct" in df.columns else np.zeros(len(df))

    fig, ax1 = plt.subplots(figsize=(7.5, 2.3))
    ax2 = ax1.twinx()

    l1 = ax1.plot(years, roe, marker="o", linewidth=2, color="#0D47A1", label="ROE (%)")
    l2 = ax2.plot(years, roce, marker="s", linewidth=2, linestyle="--", color="#D97706", label="ROCE (%)")

    ax1.set_title("ROE & ROCE Dual-Axis Trajectory (%)", fontsize=9.5, fontweight="bold", color="#0F2537")
    ax1.set_ylabel("ROE (%)", fontsize=8, color="#0D47A1")
    ax2.set_ylabel("ROCE (%)", fontsize=8, color="#D97706")
    ax1.tick_params(axis="x", labelsize=7.5, rotation=20)
    ax1.tick_params(axis="y", labelsize=7.5)
    ax2.tick_params(axis="y", labelsize=7.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    lines = l1 + l2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, fontsize=7.5, frameon=False, loc="upper left")
    return _fig_to_image(fig, width_mm=182, height_mm=54)


def make_bs_stacked_chart(bs_c: pd.DataFrame) -> Image:
    df = bs_c.tail(8).copy()
    years = df["year"].astype(str).tolist()
    equity = (df["equity_capital"].fillna(0) + df["reserves"].fillna(0)).values
    borrow = df["borrowings"].fillna(0).values
    other_liab = df["other_liabilities"].fillna(0).values

    fig, ax = plt.subplots(figsize=(3.7, 2.3))
    ax.bar(years, equity, color="#1E3A5F", label="Equity")
    ax.bar(years, borrow, bottom=equity, color="#C62828", label="Borrowings")
    ax.bar(years, other_liab, bottom=equity + borrow, color="#90A4AE", label="Other Liab.")
    ax.set_title("Balance Sheet Composition", fontsize=8.5, fontweight="bold", color="#0F2537")
    ax.tick_params(axis="x", labelsize=6.5, rotation=30)
    ax.tick_params(axis="y", labelsize=7)
    ax.legend(fontsize=6.5, frameon=False, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return _fig_to_image(fig, width_mm=88, height_mm=52)


def make_cf_waterfall_chart(cf_c: pd.DataFrame) -> Image:
    latest = cf_c.iloc[-1]
    cfo = float(latest.get("operating_activity", 0) or 0)
    cfi = float(latest.get("investing_activity", 0) or 0)
    cff = float(latest.get("financing_activity", 0) or 0)
    net_cf = float(latest.get("net_cash_flow", cfo + cfi + cff) or 0)

    labels = ["CFO", "CFI", "CFF", "Net CF"]
    vals = [cfo, cfi, cff, net_cf]
    bottoms = [0, cfo, cfo + cfi, 0]
    bar_colors = [
        "#2E7D32" if cfo >= 0 else "#C62828",
        "#2E7D32" if cfi >= 0 else "#C62828",
        "#2E7D32" if cff >= 0 else "#C62828",
        "#0D47A1" if net_cf >= 0 else "#B71C1C",
    ]

    fig, ax = plt.subplots(figsize=(3.7, 2.3))
    ax.bar(labels, vals, bottom=bottoms, color=bar_colors, width=0.5)
    ax.axhline(0, color="#333333", linewidth=0.8)
    ax.set_title(f"Cash Flow Waterfall ({latest.get('year', 'Latest')})", fontsize=8.5, fontweight="bold", color="#0F2537")
    ax.tick_params(axis="both", labelsize=7.5)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    return _fig_to_image(fig, width_mm=88, height_mm=52)


def build_tearsheet_pdf(
    cid: str,
    cname: str,
    sector: str,
    pnl_c: pd.DataFrame,
    bs_c: pd.DataFrame,
    cf_c: pd.DataFrame,
    rat_c: pd.DataFrame,
    pros_list: list,
    cons_list: list,
    cap_label: str,
    cfo_qual: str,
    capex_lbl: str,
    out_path: str,
):
    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
        topMargin=11 * mm,
        bottomMargin=11 * mm,
    )

    styles = getSampleStyleSheet()
    hdr_title = ParagraphStyle("HdrTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=colors.white, leading=17, wordWrap="CJK")
    hdr_sub = ParagraphStyle("HdrSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CFD8DC"), leading=11, wordWrap="CJK")
    kpi_lbl = ParagraphStyle("KpiLbl", parent=styles["Normal"], fontName="Helvetica", fontSize=7.5, textColor=colors.HexColor("#546E7A"), leading=10, wordWrap="CJK")
    kpi_val = ParagraphStyle("KpiVal", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11.5, textColor=NAVY, leading=14, wordWrap="CJK")
    sec_hdr = ParagraphStyle("SecHdr", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=NAVY, leading=13, spaceBefore=4, spaceAfter=4, wordWrap="CJK")
    pro_style = ParagraphStyle("ProTxt", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, textColor=GREEN_TXT, leading=11, wordWrap="CJK")
    con_style = ParagraphStyle("ConTxt", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, textColor=RED_TXT, leading=11, wordWrap="CJK")
    badge_style = ParagraphStyle("BadgeTxt", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9, textColor=BADGE_TXT, leading=12, wordWrap="CJK")

    latest_r = rat_c.iloc[-1] if not rat_c.empty else pd.Series(dtype=float)

    story = []

    # ---------------- PAGE 1 ----------------
    header_tbl = Table(
        [[
            Paragraph(f"{cname} ({cid})", hdr_title),
            Paragraph(f"Sector: {sector}<br/>Nifty 100 Equity Tearsheet", hdr_sub),
        ]],
        colWidths=[122 * mm, 62 * mm],
    )
    header_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), NAVY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ])
    )
    story.append(header_tbl)
    story.append(Spacer(1, 5 * mm))

    # 6 KPI Tiles (2 rows x 3 cols)
    kpis = [
        ("5Y Revenue CAGR", _fmt_num(latest_r.get("revenue_cagr_5yr"), "%")),
        ("5Y Net Profit CAGR", _fmt_num(latest_r.get("pat_cagr_5yr"), "%")),
        ("Return on Equity (ROE)", _fmt_num(latest_r.get("return_on_equity_pct"), "%")),
        ("Return on Capital (ROCE)", _fmt_num(latest_r.get("roce_pct"), "%")),
        ("Debt / Equity Ratio", _fmt_num(latest_r.get("debt_to_equity"), "x", 2)),
        ("Free Cash Flow (Latest)", f"INR {_fmt_num(latest_r.get('free_cash_flow_cr'), ' Cr', 0)}"),
    ]

    def _tile(lbl, val):
        return Paragraph(f"{lbl}<br/><b><font size='11' color='#0F2537'>{val}</font></b>", kpi_lbl)

    kpi_grid = Table(
        [
            [_tile(*kpis[0]), _tile(*kpis[1]), _tile(*kpis[2])],
            [_tile(*kpis[3]), _tile(*kpis[4]), _tile(*kpis[5])],
        ],
        colWidths=[61.3 * mm, 61.3 * mm, 61.3 * mm],
    )
    kpi_grid.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
            ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )
    story.append(kpi_grid)
    story.append(Spacer(1, 5 * mm))

    # Charts on Page 1
    story.append(make_rev_pat_chart(pnl_c))
    story.append(Spacer(1, 4 * mm))
    story.append(make_roe_roce_chart(rat_c))

    # ---------------- PAGE 2 ----------------
    story.append(PageBreak())

    p2_hdr = Table(
        [[Paragraph(f"{cname} ({cid}) — Capital Structure, Cash Flows & Automated Insights", hdr_title)]],
        colWidths=[184 * mm],
    )
    p2_hdr.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SLATE),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    story.append(p2_hdr)
    story.append(Spacer(1, 4 * mm))

    # Side-by-side Balance Sheet Stacked Bar & Cash Flow Waterfall
    charts_p2 = Table(
        [[make_bs_stacked_chart(bs_c), make_cf_waterfall_chart(cf_c)]],
        colWidths=[92 * mm, 92 * mm],
    )
    charts_p2.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ])
    )
    story.append(charts_p2)
    story.append(Spacer(1, 4 * mm))

    # Capital Allocation Badge
    badge_tbl = Table(
        [[
            Paragraph(
                f"CAPITAL ALLOCATION PATTERN: {cap_label.upper()}  |  CFO Quality: {cfo_qual}  |  CapEx Profile: {capex_lbl}",
                badge_style,
            )
        ]],
        colWidths=[184 * mm],
    )
    badge_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BADGE_BG),
            ("BOX", (0, 0), (-1, -1), 0.8, BADGE_TXT),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(badge_tbl)
    story.append(Spacer(1, 5 * mm))

    # Pros Section (Green Bullets)
    story.append(Paragraph("KEY STRENGTHS (AUTOMATED NLP PROS)", sec_hdr))
    pro_rows = [
        [Paragraph(f"&#9679;  {p['text']} <i>(Confidence: {p['confidence_pct']}%)</i>", pro_style)]
        for p in pros_list[:6]
    ]
    if not pro_rows:
        pro_rows = [[Paragraph("&#9679;  Stable operational profile within Nifty 100 universe.", pro_style)]]

    pro_tbl = Table(pro_rows, colWidths=[184 * mm])
    pro_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), GREEN_BG),
            ("BOX", (0, 0), (-1, -1), 0.5, GREEN_TXT),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(pro_tbl)
    story.append(Spacer(1, 5 * mm))

    # Cons Section (Red Bullets)
    story.append(Paragraph("KEY RISKS & MONITORABLES (AUTOMATED NLP CONS)", sec_hdr))
    con_rows = [
        [Paragraph(f"&#9679;  {c['text']} <i>(Confidence: {c['confidence_pct']}%)</i>", con_style)]
        for c in cons_list[:6]
    ]
    if not con_rows:
        con_rows = [[Paragraph("&#9679;  Macroeconomic and sector margin cyclicality remain key monitorables.", con_style)]]

    con_tbl = Table(con_rows, colWidths=[184 * mm])
    con_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), RED_BG),
            ("BOX", (0, 0), (-1, -1), 0.5, RED_TXT),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(con_tbl)

    doc.build(story)


def generate_tearsheets(sample_tickers=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs("output", exist_ok=True)

    c1 = sqlite3.connect(NIFTY_DB)
    companies = pd.read_sql_query("SELECT company_id, company_name FROM companies", c1)
    sectors = pd.read_sql_query("SELECT company_id, broad_sector FROM sectors", c1)
    pnl = pd.read_sql_query("SELECT company_id, year, sales, net_profit FROM profitandloss", c1)
    bs = pd.read_sql_query("SELECT company_id, year, equity_capital, reserves, borrowings, other_liabilities FROM balancesheet", c1)
    cf = pd.read_sql_query("SELECT company_id, year, operating_activity, investing_activity, financing_activity, net_cash_flow FROM cashflow", c1)
    c1.close()

    c2 = sqlite3.connect(FINANCE_DB)
    ratios = pd.read_sql_query("SELECT * FROM financial_ratios", c2)
    c2.close()

    pros_cons_df = pd.read_csv(PROS_CONS_CSV) if os.path.exists(PROS_CONS_CSV) else pd.DataFrame()
    cf_intel_df = pd.read_excel(CF_INTEL_XLSX, sheet_name="CashFlow_Intelligence") if os.path.exists(CF_INTEL_XLSX) else pd.DataFrame()

    for df in [companies, sectors, pnl, bs, cf, ratios, pros_cons_df, cf_intel_df]:
        if not df.empty and "company_id" in df.columns:
            df["company_id"] = df["company_id"].apply(_clean_id)

    for df in [pnl, bs, cf, ratios]:
        if not df.empty and "year" in df.columns:
            df["year_num"] = df["year"].astype(str).str.extract(r"(\d{4})").astype(float)

    sector_map = sectors.drop_duplicates("company_id").set_index("company_id")["broad_sector"].to_dict()
    cf_map = cf_intel_df.drop_duplicates("company_id").set_index("company_id").to_dict(orient="index") if not cf_intel_df.empty else {}

    target_df = companies.drop_duplicates("company_id")
    if sample_tickers:
        target_df = target_df[target_df["company_id"].isin(sample_tickers)]

    generated_count = 0
    skipped_rows = []

    for _, row in target_df.iterrows():
        cid = row["company_id"]
        cname = row["company_name"] if pd.notna(row["company_name"]) else cid
        sector = sector_map.get(cid, "Unknown")

        p_c = pnl[pnl["company_id"] == cid].sort_values("year_num")
        b_c = bs[bs["company_id"] == cid].sort_values("year_num")
        c_c = cf[cf["company_id"] == cid].sort_values("year_num")
        r_c = ratios[ratios["company_id"] == cid].sort_values("year_num")

        if len(p_c) < 3 or len(b_c) < 3 or len(c_c) < 3:
            skipped_rows.append({"company_id": cid, "company_name": cname, "years_available": min(len(p_c), len(b_c), len(c_c)), "reason": "Fewer than 3 years of data"})
            continue

        pc_c = pros_cons_df[pros_cons_df["company_id"] == cid] if not pros_cons_df.empty else pd.DataFrame()
        pros_list = pc_c[pc_c["type"] == "pro"].to_dict(orient="records") if not pc_c.empty else []
        cons_list = pc_c[pc_c["type"] == "con"].to_dict(orient="records") if not pc_c.empty else []

        intel = cf_map.get(cid, {})
        cap_label = intel.get("capital_allocation_label", "Balanced Compounder")
        cfo_qual = intel.get("cfo_quality_label", "Moderate")
        capex_lbl = intel.get("capex_label", "Moderate")

        out_path = os.path.join(OUT_DIR, f"{cid}_tearsheet.pdf")
        build_tearsheet_pdf(cid, cname, sector, p_c, b_c, c_c, r_c, pros_list, cons_list, cap_label, cfo_qual, capex_lbl, out_path)
        generated_count += 1

    pd.DataFrame(skipped_rows, columns=["company_id", "company_name", "years_available", "reason"]).to_csv(SKIPPED_CSV, index=False)
    print(f"[Day 33 & 34] Generated {generated_count} tearsheet PDFs in '{OUT_DIR}/' | Skipped: {len(skipped_rows)}")


if __name__ == "__main__":
    generate_tearsheets()