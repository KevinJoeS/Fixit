"""Device photos: upload, analysis and the user's review of each finding."""

import logging
import uuid
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import InvalidInput, NotFound
from app.diagnostic_rules.loader import CategoryRules, get_categories
from app.models import Device, DeviceImage, DiagnosticSession, ImageAnalysis, User
from app.schemas.device import AnalysisOut, ImageOut
from app.services import devices
from app.services.safety.alerts import raise_alerts
from app.services.safety.engine import SafetyEngine
from app.services.storage import FileStore, clean_image
from app.services.troubleshooting.engine import ImageEvidence
from app.services.troubleshooting.rule_store import active_rule_ids
from app.services.vision.base import RawFinding, VisionError, VisionProvider
from app.services.vision.preprocess import prepare

logger = logging.getLogger(__name__)
MAX_FILES_PER_UPLOAD = 10
PHOTO_LIMITS = "Ordinary photos cannot show battery health, electrical faults or damage inside the device."
WITHHELD = "FixIt withheld the model's wording here, because it went beyond what a photo can show."


def upload(
    db: Session,
    user: User,
    device_id: uuid.UUID,
    files: list[tuple[str, bytes]],
    views: list[str],
    store: FileStore,
    settings: Settings,
    session_id: uuid.UUID | None = None,
) -> list[DeviceImage]:
    device = devices.get(db, user, device_id)
    if session_id:
        owned = select(DiagnosticSession.id).where(
            DiagnosticSession.id == session_id,
            DiagnosticSession.device_id == device.id,
            DiagnosticSession.user_id == user.id,
        )
        if db.scalar(owned) is None:
            raise NotFound("This check does not exist, or it belongs to another device.")
    category = get_categories()[device.category]
    if not files:
        raise InvalidInput("Choose at least one photo.")
    if len(files) > MAX_FILES_PER_UPLOAD:
        raise InvalidInput(f"Upload at most {MAX_FILES_PER_UPLOAD} photos at a time.")
    if len(views) != len(files):
        raise InvalidInput("Choose what each photo shows.")
    unknown = [view for view in views if category.view(view) is None]
    if unknown:
        raise InvalidInput(f"'{unknown[0]}' is not a photo type for this device.")
    stored = db.scalar(select(func.count()).select_from(DeviceImage).where(DeviceImage.device_id == device.id)) or 0
    if stored + len(files) > settings.max_images_per_device:
        raise InvalidInput(f"A device can have at most {settings.max_images_per_device} photos. Delete some first.")

    # Every file is checked before any is written, so a bad one leaves nothing behind.
    cleaned = [(name, clean_image(name, data, settings.max_image_bytes)) for name, data in files]
    saved: list[str] = []
    try:
        images = []
        for (name, clean), view in zip(cleaned, views, strict=True):
            key = store.save("images", ".jpg", clean.data)
            saved.append(key)
            images.append(
                DeviceImage(
                    device_id=device.id,
                    session_id=session_id,
                    view=view,
                    storage_key=key,
                    original_name=name.replace("\\", "/").rsplit("/", 1)[-1][-200:],
                    content_type="image/jpeg",
                    size_bytes=len(clean.data),
                    width=clean.width,
                    height=clean.height,
                )
            )
        db.add_all(images)
        db.flush()
    except Exception:
        for key in saved:
            store.delete(key)
        raise
    return images


def get(db: Session, user: User, image_id: uuid.UUID) -> DeviceImage:
    query = select(DeviceImage).join(Device).where(DeviceImage.id == image_id, Device.user_id == user.id)
    image = db.scalar(query)
    if image is None:
        raise NotFound("This photo does not exist. It may have been deleted.")
    return image


def list_for(db: Session, user: User, device_id: uuid.UUID) -> list[DeviceImage]:
    return list(devices.get(db, user, device_id).images)


def delete(db: Session, user: User, image_id: uuid.UUID) -> str:
    image = get(db, user, image_id)
    key = image.storage_key
    db.delete(image)
    db.flush()
    return key


def _screened(text: str, safety: SafetyEngine) -> str:
    """A vision model may describe damage. It may not give instructions or claim internal faults."""
    reason = safety.screen_observation(text)
    if reason is None:
        return text
    logger.warning("Text from the vision model was withheld: %s", reason)
    return WITHHELD


def _finding(raw: RawFinding, category: CategoryRules, provider: VisionProvider, safety: SafetyEngine) -> dict:
    damage = category.damage_class(raw.damage_class)
    assert damage is not None  # providers may only return the classes they were given
    return {
        "id": uuid.uuid4().hex[:12],
        "damage_class": damage.key,
        "label": damage.label,
        "certainty": raw.certainty,
        "confidence": raw.confidence,
        "confidence_note": provider.confidence_note,
        "location": asdict(raw.box) if raw.box else None,
        "evidence": _screened(raw.evidence, safety),
        "consequences": damage.consequences,
        "next_action": damage.next_action,
        "uncertainty": damage.uncertainty,
        "review": None,
    }


def analyse(
    db: Session,
    user: User,
    image_id: uuid.UUID,
    store: FileStore,
    provider: VisionProvider | None,
    safety: SafetyEngine,
) -> ImageAnalysis:
    image = get(db, user, image_id)
    category = get_categories()[image.device.category]
    view = category.view(image.view)
    if view is None:
        raise InvalidInput("This photo's type is no longer supported. Upload it again.")

    analysis = ImageAnalysis(image_id=image.id, provider="none", limitations=[PHOTO_LIMITS])
    if provider is None:
        analysis.status = "unavailable"
        analysis.summary = "No vision model is set up on this server, so FixIt did not analyse this photo."
    else:
        analysis.provider, analysis.model = provider.provider, provider.model
        candidates = [damage for key in view.damage if (damage := category.damage_class(key))]
        try:
            prepared = prepare(store.read(image.storage_key))
            analysis.quality_notes = prepared.quality_notes
            output = provider.analyse(prepared, device_name=category.name, view=view, candidates=candidates)
        except (VisionError, OSError) as exc:
            logger.warning("Analysis of image %s failed: %s", image.id, exc)
            analysis.status = "failed"
            analysis.summary = "The analysis did not finish. Your photo is saved, so you can try again."
        else:
            analysis.status = "completed"
            analysis.summary = _screened(output.summary, safety)
            analysis.findings = [_finding(raw, category, provider, safety) for raw in output.findings]
            analysis.limitations = [*output.limitations, PHOTO_LIMITS]
    image.analyses.append(analysis)
    db.flush()

    hits = safety.check_image_findings((f["damage_class"], f["certainty"]) for f in analysis.findings or [])
    raise_alerts(
        db,
        hits,
        device_id=image.device_id,
        session_id=image.session_id,
        analysis_id=analysis.id,
        rule_ids=active_rule_ids(db, category.slug),
    )
    return analysis


def review_finding(
    db: Session, user: User, image_id: uuid.UUID, finding_id: str, review: str, safety: SafetyEngine
) -> DeviceImage:
    """Records whether the user sees the damage too. A rejected finding stops counting as evidence."""
    image = get(db, user, image_id)
    analysis = image.analyses[-1] if image.analyses else None
    finding = next((f for f in (analysis.findings if analysis else []) if f["id"] == finding_id), None)
    if analysis is None or finding is None:
        raise NotFound("This finding does not exist any more. Reload the page.")
    analysis.findings = [{**f, "review": review} if f["id"] == finding_id else f for f in analysis.findings]
    if review == "confirmed":
        raise_alerts(
            db,
            safety.check_image_findings([(finding["damage_class"], "visible")]),
            device_id=image.device_id,
            session_id=image.session_id,
            analysis_id=analysis.id,
            rule_ids=active_rule_ids(db, image.device.category),
        )
    else:
        _close_cautions(db, image, finding["damage_class"], safety)
    db.flush()
    return image


def _close_cautions(db: Session, image: DeviceImage, damage_class: str, safety: SafetyEngine) -> None:
    """The user looked and does not see it, so the caution has done its job. Critical alerts stay open."""
    conditions = {hit.condition.key for hit in safety.check_image_findings([(damage_class, "possible")])}
    for alert in devices.open_alerts(db, [image.device_id]):
        if alert.severity == "caution" and alert.condition_key in conditions:
            alert.resolved_at = datetime.now(UTC)
            alert.resolution = "You looked at the device and did not see this."


def evidence_from(images: list[DeviceImage]) -> list[ImageEvidence]:
    found = []
    for image in images:
        analysis = image.analyses[-1] if image.analyses else None
        for finding in analysis.findings if analysis and analysis.status == "completed" else []:
            if finding["review"] != "rejected":
                found.append(
                    ImageEvidence(
                        str(analysis.id),
                        finding["damage_class"],
                        finding["certainty"],
                        finding["review"] == "confirmed",
                    )
                )
    return found


def to_out(image: DeviceImage) -> ImageOut:
    view = get_categories()[image.device.category].view(image.view)
    analysis = image.analyses[-1] if image.analyses else None
    return ImageOut(
        id=image.id,
        created_at=image.created_at,
        device_id=image.device_id,
        session_id=image.session_id,
        view=image.view,
        view_label=view.label if view else image.view,
        original_name=image.original_name,
        width=image.width,
        height=image.height,
        analysis=AnalysisOut.model_validate(analysis) if analysis else None,
    )
