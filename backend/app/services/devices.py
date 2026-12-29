"""Devices, their specifications and what happened to them."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import InvalidInput, NotFound
from app.diagnostic_rules.loader import CategoryRules, get_categories
from app.models import Device, DeviceSpecification, DeviceUsageHistory, RepairReport, SafetyAlert, User
from app.schemas.device import (
    AlertOut,
    CategoryOut,
    DeviceIn,
    DeviceOut,
    ImageViewOut,
    ProblemGroupOut,
    ResolveAlertIn,
    SpecificationOut,
    UsageEventIn,
    UsageEventOut,
)


def category_or_error(slug: str) -> CategoryRules:
    category = get_categories().get(slug)
    if category is None:
        raise InvalidInput("FixIt does not support this device category yet.", code="unknown_category")
    return category


def device_name(device: Device) -> str:
    return f"{device.brand} {device.model}"


def age_in_years(device: Device, today: date | None = None) -> float:
    today = today or date.today()
    if device.purchase_year is not None:
        return float(max(0, today.year - device.purchase_year))
    # An approximate age was true on the day it was entered, so it keeps growing from there.
    entered = device.created_at.date() if device.created_at else today
    return round(float(device.approximate_age_years or 0) + (today - entered).days / 365.25, 1)


def _clean_specifications(category: CategoryRules, given: dict[str, str | int]) -> list[DeviceSpecification]:
    fields = {field.key: field for field in category.specifications}
    rows = []
    for key, raw in given.items():
        field = fields.get(key)
        if field is None:
            raise InvalidInput(f"'{key}' is not a specification of this device category.")
        text = str(raw).strip()
        if not text:
            continue
        if field.type == "choice" and text not in field.options:
            raise InvalidInput(f"{field.label}: choose one of the listed options.")
        if field.type == "integer":
            if not text.isdigit():
                raise InvalidInput(f"{field.label}: enter a whole number.")
            number = int(text)
            if (field.min is not None and number < field.min) or (field.max is not None and number > field.max):
                raise InvalidInput(f"{field.label}: enter a number from {field.min} to {field.max}.")
            text = str(number)
        if len(text) > 200:
            raise InvalidInput(f"{field.label}: use 200 characters or fewer.")
        rows.append(DeviceSpecification(key=key, value=text, unit=field.unit))
    return rows


def _apply(device: Device, data: DeviceIn) -> None:
    category = category_or_error(data.category)
    if data.usage_profile and data.usage_profile not in {profile.key for profile in category.usage_profiles}:
        raise InvalidInput("Choose a use from the list.")
    for name, value in data.model_dump(exclude={"specifications"}).items():
        setattr(device, name, value)
    if data.purchase_year is not None:
        device.approximate_age_years = None
    if data.warranty_status != "active":
        device.warranty_expires_on = None
    elif data.warranty_expires_on and data.warranty_expires_on < date.today():
        raise InvalidInput("This warranty end date has passed. Choose 'Expired', or correct the date.")


def create(db: Session, user: User, data: DeviceIn) -> Device:
    device = Device(user_id=user.id)
    _apply(device, data)
    device.specifications = _clean_specifications(category_or_error(data.category), data.specifications)
    db.add(device)
    db.flush()
    db.refresh(device)
    return device


def get(db: Session, user: User, device_id: uuid.UUID) -> Device:
    device = db.scalar(select(Device).where(Device.id == device_id, Device.user_id == user.id))
    if device is None:
        raise NotFound("This device does not exist. It may have been deleted.")
    return device


def list_for(db: Session, user: User) -> list[Device]:
    query = (
        select(Device)
        .where(Device.user_id == user.id)
        .options(selectinload(Device.specifications), selectinload(Device.usage_history))
        .order_by(Device.created_at.desc())
    )
    return list(db.scalars(query))


def update(db: Session, user: User, device_id: uuid.UUID, data: DeviceIn) -> Device:
    device = get(db, user, device_id)
    if data.category != device.category:
        raise InvalidInput("A device's category cannot change. Register it again under the right category.")
    _apply(device, data)
    fresh = {row.key: row for row in _clean_specifications(category_or_error(data.category), data.specifications)}
    for row in list(device.specifications):
        if row.key in fresh:
            row.value = fresh.pop(row.key).value
        else:
            device.specifications.remove(row)
    device.specifications.extend(fresh.values())
    db.flush()
    db.refresh(device)
    return device


def delete(db: Session, user: User, device_id: uuid.UUID) -> list[str]:
    """Deletes the device and everything about it. Returns the stored files to remove after the commit."""
    device = get(db, user, device_id)
    keys = [image.storage_key for image in device.images]
    keys += db.scalars(select(RepairReport.pdf_key).where(RepairReport.device_id == device.id))
    db.delete(device)
    db.flush()
    return keys


def add_usage_event(db: Session, user: User, device_id: uuid.UUID, data: UsageEventIn) -> Device:
    device = get(db, user, device_id)
    state = lifecycle(device)
    if state in {"replaced", "recycled"}:
        raise InvalidInput(f"This device is already recorded as {state}.")
    if data.event == "in_use" and state != "repaired" and state != "kept_in_use":
        raise InvalidInput("Record the repair first, then confirm that the device is still in use.")
    last = device.usage_history[-1].occurred_on if device.usage_history else None
    if last and data.occurred_on < last:
        raise InvalidInput(f"Choose a date on or after the last entry ({last.isoformat()}).")
    device.usage_history.append(DeviceUsageHistory(**data.model_dump()))
    db.flush()
    db.refresh(device)
    return device


def remove_last_usage_event(db: Session, user: User, device_id: uuid.UUID) -> Device:
    device = get(db, user, device_id)
    if not device.usage_history:
        raise InvalidInput("There is no entry to undo.")
    device.usage_history.remove(device.usage_history[-1])
    db.flush()
    db.refresh(device)
    return device


def lifecycle(device: Device) -> str | None:
    """The device's confirmed state, from its recorded history."""
    state = None
    for entry in device.usage_history:
        if entry.event == "repaired":
            state = "repaired"
        elif entry.event == "in_use":
            state = "kept_in_use"
        else:
            state = entry.event
    return state


# Safety alerts


def open_alerts(db: Session, device_ids: list[uuid.UUID]) -> list[SafetyAlert]:
    query = (
        select(SafetyAlert)
        .where(SafetyAlert.device_id.in_(device_ids), SafetyAlert.resolved_at.is_(None))
        .order_by(SafetyAlert.severity.desc(), SafetyAlert.created_at.desc())
    )
    return list(db.scalars(query))


def resolve_alert(db: Session, user: User, alert_id: uuid.UUID, data: ResolveAlertIn) -> SafetyAlert:
    query = select(SafetyAlert).join(Device, Device.id == SafetyAlert.device_id)
    alert = db.scalar(query.where(SafetyAlert.id == alert_id, Device.user_id == user.id))
    if alert is None:
        raise NotFound("This alert does not exist. It may have been deleted.")
    reasons = {
        "inspected": "You confirmed that a professional inspected the device and said it is safe.",
        "mistake": "You confirmed that this condition is not present.",
    }
    now = datetime.now(UTC)
    # The same hazard may have been flagged more than once, by a photo and by an answer.
    for item in open_alerts(db, [alert.device_id]):
        if item.condition_key == alert.condition_key:
            item.resolved_at = now
            item.resolution = " ".join(filter(None, [reasons[data.reason], data.note]))
    db.flush()
    return alert


# Presentation


def to_out(db: Session, device: Device, alerts: list[SafetyAlert] | None = None) -> DeviceOut:
    category = get_categories()[device.category]
    labels = {field.key: field.label for field in category.specifications}
    order = list(labels)
    profiles = {profile.key: profile.label for profile in category.usage_profiles}
    if alerts is None:
        alerts = open_alerts(db, [device.id])
    return DeviceOut(
        **{
            name: getattr(device, name)
            for name in (
                "id", "created_at", "updated_at", "category", "brand", "model", "purchase_year",
                "approximate_age_years", "weight_kg", "condition", "warranty_status", "warranty_expires_on",
                "usage_profile", "usage_notes",
            )
        },
        category_name=category.name,
        name=device_name(device),
        age_years=age_in_years(device),
        usage_profile_label=profiles.get(device.usage_profile or ""),
        specifications=[
            SpecificationOut(key=row.key, label=labels.get(row.key, row.key), value=row.value, unit=row.unit)
            for row in sorted(device.specifications, key=lambda row: order.index(row.key) if row.key in order else 99)
        ],
        usage_history=[UsageEventOut.model_validate(entry) for entry in device.usage_history],
        open_alerts=[AlertOut.model_validate(alert) for alert in alerts if alert.device_id == device.id],
    )  # fmt: skip


def category_out(category: CategoryRules) -> CategoryOut:
    return CategoryOut(
        slug=category.slug,
        name=category.name,
        specifications=category.specifications,
        usage_profiles=category.usage_profiles,
        image_views=[ImageViewOut(key=v.key, label=v.label, guidance=v.guidance) for v in category.image_views],
        planning=category.planning,
        problem_groups=[
            ProblemGroupOut(
                key=key, label=label, problems=[p.title for p in category.problems.values() if p.group == key]
            )
            for key, label in category.groups.items()
        ],
    )
