"""Stores safety hits as alerts."""

import uuid
from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SafetyAlert
from app.services.safety.engine import SafetyHit


def raise_alerts(
    db: Session,
    hits: Sequence[SafetyHit],
    *,
    device_id: uuid.UUID,
    rule_ids: Mapping[tuple[str, str], uuid.UUID],
    session_id: uuid.UUID | None = None,
    analysis_id: uuid.UUID | None = None,
) -> list[SafetyAlert]:
    """Creates one alert for each condition that has none open yet. A critical hit upgrades a caution."""
    query = select(SafetyAlert).where(SafetyAlert.device_id == device_id, SafetyAlert.resolved_at.is_(None))
    existing = {(alert.condition_key, alert.severity) for alert in db.scalars(query)}
    created = []
    for hit in hits:
        identity = (hit.condition.key, hit.severity)
        if identity in existing or (hit.condition.key, "critical") in existing:
            continue
        existing.add(identity)
        alert = SafetyAlert(
            device_id=device_id,
            session_id=session_id,
            image_analysis_id=analysis_id,
            rule_id=rule_ids.get(("safety", hit.condition.key)),
            condition_key=hit.condition.key,
            severity=hit.severity,
            source=hit.source,
            title=hit.condition.title,
            message=hit.condition.message,
            actions=hit.condition.actions,
            trigger=hit.trigger,
        )
        db.add(alert)
        created.append(alert)
    db.flush()
    return created
