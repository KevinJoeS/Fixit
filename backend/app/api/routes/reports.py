import re
import uuid

from fastapi import APIRouter, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, Db, Diagnosis, Store
from app.core.errors import NotFound
from app.schemas.repair import GenerateReportIn, ReportOut, ReportSummary
from app.services.reporting import service as reports

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("")
def list_reports(user: CurrentUser, db: Db) -> list[ReportSummary]:
    return [reports.summary_out(report) for report in reports.list_for(db, user)]


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_report(data: GenerateReportIn, user: CurrentUser, db: Db, diagnosis: Diagnosis, store: Store) -> ReportOut:
    return reports.to_out(reports.generate(db, user, diagnosis, data.session_id, data.assessment_id, store))


@router.get("/{report_id}")
def get_report(report_id: uuid.UUID, user: CurrentUser, db: Db) -> ReportOut:
    return reports.to_out(reports.get(db, user, report_id))


@router.get("/{report_id}/download", response_class=FileResponse)
def download_report(report_id: uuid.UUID, user: CurrentUser, db: Db, store: Store) -> FileResponse:
    report = reports.get(db, user, report_id)
    path = store.path(report.pdf_key)
    if not path.is_file():
        raise NotFound("The PDF is missing from storage. Create the report again.")
    device = re.sub(r"[^A-Za-z0-9]+", "-", report.snapshot["device"]["name"]).strip("-") or "device"
    name = f"FixIt-{device}-{report.created_at:%Y-%m-%d}.pdf"
    return FileResponse(
        path, media_type="application/pdf", filename=name, headers={"Cache-Control": "private, no-store"}
    )
