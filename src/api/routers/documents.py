"""Annual report and corporate document links endpoint."""

from fastapi import APIRouter, HTTPException
from src.api.database import fetch_all, fetch_one, normalize_ticker

router = APIRouter(tags=["Documents"])


@router.get("/companies/{ticker}/documents")
def get_company_documents(ticker: str) -> dict:
    """Return annual report and filing links with URL validity flags for a company."""
    cid = normalize_ticker(ticker)
    company = fetch_one("SELECT company_id, company_name FROM companies WHERE UPPER(company_id) = ?", (cid,))
    if company is None:
        raise HTTPException(status_code=404, detail=f"Company ticker '{ticker}' not found")

    rows = fetch_all("SELECT * FROM documents")
    docs = []
    for row in rows:
        vals = list(row.values())
        if len(vals) >= 4 and str(vals[1]).strip().upper() == company["company_id"].upper():
            url = str(vals[3] or "").strip()
            docs.append(
                {
                    "document_type": str(vals[2] or "Annual Report").strip(),
                    "url": url,
                    "is_url_valid": url.startswith("http://") or url.startswith("https://"),
                }
            )

    return {
        "company_id": company["company_id"],
        "company_name": company["company_name"],
        "documents": docs,
    }
