"""Figures for the dashboard. Everything is counted from stored rows."""

import uuid
from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.diagnostic_rules.loader import get_categories
from app.models import DiagnosticSession, RepairAssessment, RepairReport, User
from app.schemas.repair import DashboardSummary, DeviceImpact, ImpactOut
from app.services import devices
from app.services.impact import engine
from app.services.reporting.service import summary_out as report_summary
from app.services.troubleshooting.service import DiagnosisService

RECENT = 5


def _assessed_devices(db: Session, user: User) -> set[uuid.UUID]:
    query = select(DiagnosticSession.device_id).where(
        DiagnosticSession.user_id == user.id, DiagnosticSession.status != "in_progress"
    )
    return set(db.scalars(query.distinct()))


def _latest_outcomes(db: Session, user: User) -> dict[uuid.UUID, str]:
    """The newest recommendation for each device. A device with an open critical alert needs an inspection first."""
    query = (
        select(RepairAssessment.device_id, RepairAssessment.outcome)
        .where(RepairAssessment.user_id == user.id)
        .order_by(RepairAssessment.device_id, RepairAssessment.created_at.desc())
        .ext(distinct_on(RepairAssessment.device_id))
    )
    outcomes = {device_id: outcome for device_id, outcome in db.execute(query)}
    for alert in devices.open_alerts(db, [device.id for device in devices.list_for(db, user)]):
        if alert.severity == "critical":
            outcomes[alert.device_id] = "professional_inspection_required"
    return outcomes


def summary(db: Session, user: User, diagnosis: DiagnosisService) -> DashboardSummary:
    owned = devices.list_for(db, user)
    statuses = Counter(
        dict(
            db.execute(
                select(DiagnosticSession.status, func.count())
                .where(DiagnosticSession.user_id == user.id)
                .group_by(DiagnosticSession.status)
            ).all()
        )
    )
    reports = db.scalars(
        select(RepairReport)
        .where(RepairReport.user_id == user.id)
        .order_by(RepairReport.created_at.desc())
        .limit(RECENT)
    )
    alerts = devices.open_alerts(db, [device.id for device in owned])
    return DashboardSummary(
        devices=len(owned),
        devices_assessed=len(_assessed_devices(db, user)),
        sessions_total=sum(statuses.values()),
        sessions_in_progress=statuses["in_progress"],
        open_alerts=sum(alert.severity == "critical" for alert in alerts),
        recent_sessions=[
            diagnosis.summary_out(session).model_dump(mode="json") for session in diagnosis.list_for(user, limit=RECENT)
        ],
        recent_reports=[report_summary(report) for report in reports],
    )


def impact(db: Session, user: User) -> ImpactOut:
    assessed = _assessed_devices(db, user)
    outcomes = _latest_outcomes(db, user)
    facts: list[engine.DeviceFacts] = []
    rows: list[DeviceImpact] = []
    for device in devices.list_for(db, user):
        planning = get_categories()[device.category].planning
        state = devices.lifecycle(device) or ("assessed" if device.id in assessed else "not_assessed")
        added = [entry.expected_additional_years for entry in device.usage_history if entry.expected_additional_years]
        fact = engine.DeviceFacts(
            state=state,
            weight_kg=float(device.weight_kg or planning.weight_kg),
            weight_is_assumption=device.weight_kg is None,
            repair_recommended=outcomes.get(device.id) == "repair_recommended",
            additional_years=float(added[-1]) if added else None,
        )
        facts.append(fact)
        rows.append(
            DeviceImpact(
                device_id=device.id,
                name=devices.device_name(device),
                state=fact.state,
                weight_kg=fact.weight_kg,
                weight_is_assumption=fact.weight_is_assumption,
                additional_years=fact.additional_years,
            )
        )
    total = engine.totals(facts)
    counts = Counter(outcomes.values())
    return ImpactOut(
        devices_assessed=total.assessed,
        devices_repaired=total.repaired,
        devices_kept_in_use=total.kept_in_use,
        devices_replaced=total.replaced,
        waste_avoided_kg=total.waste_avoided_kg,
        potential_waste_kg=total.potential_waste_kg,
        additional_years=total.additional_years,
        outcomes={
            key: counts[key]
            for key in (
                "repair_recommended",
                "professional_inspection_required",
                "replacement_may_be_more_economical",
            )
        },
        devices=rows,
        notes=engine.NOTES,
        as_of=datetime.now(UTC),
    )
