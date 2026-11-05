from typing import List, Tuple, Optional

def compute_cagr(values: List[float], n_years: int) -> Tuple[Optional[float], str]:
    """
    Day 10: CAGR calculation handling all 6 edge cases.
    """
    if len(values) < n_years + 1:
        return None, "INSUFFICIENT"

    start_val = values[0]
    end_val = values[-1]

    if start_val == 0:
        return None, "ZERO_BASE"
    elif start_val > 0 and end_val > 0:
        cagr_val = ((end_val / start_val) ** (1 / n_years) - 1) * 100
        return round(cagr_val, 2), "NORMAL"
    elif start_val > 0 and end_val < 0:
        return None, "DECLINE_TO_LOSS"
    elif start_val < 0 and end_val > 0:
        return None, "TURNAROUND"
    elif start_val < 0 and end_val < 0:
        return None, "BOTH_NEGATIVE"

    return None, "INSUFFICIENT"