"""Builds reports: a frozen snapshot of the session, and a PDF made from that snapshot."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.models import RepairAssessment, RepairReport, User
from app.schemas.repair import ReportOut, ReportSummary
from app.services import devices
from app.services.repairability.service import HEADLINES, AssessmentService
from app.services.reporting.pdf import render_pdf
from app.services.storage import FileStore
from app.services.troubleshooting.service import DISCLAIMER, DiagnosisService


def _recommendation(status: str, alerts: list[dict[str, Any]], assessment: dict[str, Any] | None) -> dict[str, Any]:
    """The one conclusion that the page, the PDF and the list of reports all show."""
    if assessment:
        return {key: assessment[key] for key in ("outcome", "headline", "reasons")}
    stopped = status == "safety_stopped"
    if any(alert["severity"] == "critical" and not alert["resolved_at"] for alert in alerts):
        outcome = "professional_inspection_required"
        reason = "The check was stopped for safety." if stopped else "This device has an open safety alert."
        return {"outcome": outcome, "headline": HEADLINES[outcome], "reasons": [reason]}
    reason = (
        "The check was stopped for safety. The alert has been closed since, so a new check can look for the cause."
        if stopped
        else "No repair or replacement costs were assessed."
    )
    return {"outcome": None, "headline": "No repair decision yet", "reasons": [reason]}


def build_snapshot(
    user: User, diagnosis: DiagnosisService, session_id: uuid.UUID, assessment: dict[str, Any] | None
) -> dict[str, Any]:
    session = diagnosis.get(user, session_id)
    results = diagnosis.results(session).model_dump(mode="json")
    device = devices.to_out(diagnosis.db, session.device).model_dump(mode="json")
    body = results["session"]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "owner": {"name": user.name},
        "device": {
            key: device[key]
            for key in (
                "name", "category_name", "age_years", "purchase_year", "condition", "warranty_status",
                "warranty_expires_on", "usage_profile_label", "usage_notes", "specifications",
            )
        },
        "status": body["status"],
        "problem": body["problem"],
        "images": [
            {
                "id": image["id"],
                "view_label": image["view_label"],
                "analysis": image["analysis"],
                "storage_key": stored.storage_key,
            }
            for image, stored in zip(body["images"], session.images, strict=True)
        ],
        "answers": [
            {"question": item["text"], "answer": item["answer"], "source": item["source"]} for item in body["answered"]
        ],
        "faults": body["faults"],
        "alerts": body["alerts"],
        "summary": results["summary"],
        "summary_method": results["summary_method"],
        "steps": results["steps"],
        "technician_questions": results["technician_questions"],
        "uncertainties": results["uncertainties"],
        "assessment": assessment,
        "recommendation": _recommendation(body["status"], body["alerts"], assessment),
        "disclaimer": DISCLAIMER,
    }  # fmt: skip


def generate(
    db: Session,
    user: User,
    diagnosis: DiagnosisService,
    session_id: uuid.UUID,
    assessment_id: uuid.UUID | None,
    store: FileStore,
) -> RepairReport:
    session = diagnosis.get(user, session_id)
    if session.status == "in_progress":
        raise Conflict("Finish the diagnostic questions before you create a report.")
    query = select(RepairAssessment).where(
        RepairAssessment.session_id == session.id, RepairAssessment.user_id == user.id
    )
    if assessment_id:
        assessment = db.scalar(query.where(RepairAssessment.id == assessment_id))
        if assessment is None:
            raise NotFound("This assessment does not belong to this diagnosis.")
    else:
        assessment = db.scalar(query.order_by(RepairAssessment.created_at.desc()).limit(1))

    weighed = None
    if assessment:
        result = AssessmentService(db, diagnosis).reevaluate(user, assessment)
        weighed = {"inputs": assessment.inputs, **result.model_dump(mode="json")}
    snapshot = build_snapshot(user, diagnosis, session_id, weighed)
    title = f"{devices.device_name(session.device)}: {snapshot['problem']['title'] or 'device check'}"
    photos = {}
    for image in snapshot["images"]:
        try:
            photos[image["id"]] = store.read(image["storage_key"])
        except OSError:  # a missing file leaves a gap in the report, which the PDF says
            continue
    report_id = uuid.uuid4()
    key = store.save("reports", ".pdf", render_pdf(title, str(report_id), snapshot, photos))
    # Where files live on the server is nobody else's business, so it stays out of the stored copy.
    for image in snapshot["images"]:
        del image["storage_key"]
    report = RepairReport(
        id=report_id,
        user_id=user.id,
        device_id=session.device_id,
        session_id=session.id,
        assessment_id=assessment.id if assessment else None,
        title=title,
        snapshot=snapshot,
        pdf_key=key,
    )
    db.add(report)
    db.flush()
    return report


def get(db: Session, user: User, report_id: uuid.UUID) -> RepairReport:
    report = db.scalar(select(RepairReport).where(RepairReport.id == report_id, RepairReport.user_id == user.id))
    if report is None:
        raise NotFound("This report does not exist. It may have been deleted.")
    return report


def list_for(db: Session, user: User) -> list[RepairReport]:
    query = select(RepairReport).where(RepairReport.user_id == user.id).order_by(RepairReport.created_at.desc())
    return list(db.scalars(query))


def summary_out(report: RepairReport) -> ReportSummary:
    recommendation = report.snapshot.get("recommendation") or report.snapshot.get("assessment") or {}
    return ReportSummary(
        id=report.id,
        created_at=report.created_at,
        title=report.title,
        session_id=report.session_id,
        device_id=report.device_id,
        device_name=report.snapshot["device"]["name"],
        outcome=recommendation.get("outcome"),
    )


def to_out(report: RepairReport) -> ReportOut:
    return ReportOut(**summary_out(report).model_dump(), snapshot=report.snapshot)
