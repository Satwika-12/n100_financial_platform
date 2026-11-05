import csv
from typing import Dict, Any, List

def compute_cashflow_kpis(
    operating_activity: float,
    investing_activity: float,
    financing_activity: float,
    sales: float,
    operating_profit: float,
    historical_cfo_pat_ratios: List[float]
) -> Dict[str, Any]:
    """
    Day 11: Free Cash Flow, CFO Quality, CapEx Intensity, and 8-Pattern Classifier
    """
    fcf = operating_activity + investing_activity

    # CFO Quality
    valid_ratios = [r for r in historical_cfo_pat_ratios if r is not None]
    if valid_ratios:
        avg_ratio = sum(valid_ratios) / len(valid_ratios)
        if avg_ratio > 1.0:
            cfo_quality = "High Quality"
        elif 0.5 <= avg_ratio <= 1.0:
            cfo_quality = "Moderate"
        else:
            cfo_quality = "Accrual Risk"
    else:
        cfo_quality = None

    # CapEx Intensity
    capex_intensity = (abs(investing_activity) / sales * 100) if sales > 0 else None
    
    # FCF Conversion Rate
    fcf_conversion = (fcf / operating_profit * 100) if operating_profit != 0 else None

    # 8-Pattern Classifier
    cfo_sign = "+" if operating_activity >= 0 else "-"
    cfi_sign = "+" if investing_activity >= 0 else "-"
    cff_sign = "+" if financing_activity >= 0 else "-"
    
    pattern_map = {
        ("+", "-", "-"): "Shareholder Returns" if cfo_quality == "High Quality" else "Reinvestor",
        ("+", "+", "-"): "Liquidating Assets",
        ("-", "+", "+"): "Distress Signal",
        ("-", "-", "+"): "Growth Funded by Debt",
        ("+", "+", "+"): "Cash Accumulator",
        ("-", "-", "-"): "Pre-Revenue",
        ("+", "-", "+"): "Mixed"
    }

    pattern_label = pattern_map.get((cfo_sign, cfi_sign, cff_sign), "Unknown")

    return {
        "free_cash_flow": fcf,
        "cfo_quality_score": cfo_quality,
        "capex_intensity_pct": capex_intensity,
        "fcf_conversion_pct": fcf_conversion,
        "cfo_sign": cfo_sign,
        "cfi_sign": cfi_sign,
        "cff_sign": cff_sign,
        "pattern_label": pattern_label
    }

def generate_capital_allocation_csv(records: List[Dict[str, Any]], output_path: str = "output/capital_allocation.csv"):
    fieldnames = ["company_id", "year", "cfo_sign", "cfi_sign", "cff_sign", "pattern_label"]
    with open(output_path, mode="w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow({
                "company_id": rec["company_id"],
                "year": rec["year"],
                "cfo_sign": rec["cfo_sign"],
                "cfi_sign": rec["cfi_sign"],
                "cff_sign": rec["cff_sign"],
                "pattern_label": rec["pattern_label"]
            })