import csv
import io
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from db.database import get_db
from db.models import Lead

router = APIRouter(prefix="/api/leads", tags=["export"])

CSV_COLUMNS = [
    "id",
    "company_name",
    "industry",
    "country",
    "city",
    "address",
    "phone",
    "website_url",
    "has_website",
    "performance_score",
    "mobile_friendly",
    "has_ssl",
    "lead_score",
    "lead_score_tier",
    "status",
    "deal_outcome",
    "deal_value",
    "deal_currency",
    "deal_outcome_at",
]


@router.get("/export")
def export_leads(format: str = "csv", db: Session = Depends(get_db)):
    # Exclude soft-deleted leads — an export should match what the Leads
    # panel actually shows, not silently include things sitting in
    # Recently Deleted.
    leads = db.query(Lead).filter(Lead.deleted_at.is_(None)).all()

    if format == "json":
        payload = [
            {col: getattr(lead, col) for col in CSV_COLUMNS} for lead in leads
        ]
        return StreamingResponse(
            io.StringIO(json.dumps(payload, default=str, indent=2)),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=leads.json"},
        )

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for lead in leads:
        writer.writerow({col: getattr(lead, col) for col in CSV_COLUMNS})
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads.csv"},
    )
