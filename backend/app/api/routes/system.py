from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import AppSettings, Db, Model, Vision
from app.schemas.system import Capabilities, LanguageModelInfo, PhotoLimits, VisionInfo
from app.services.images import MAX_FILES_PER_UPLOAD

router = APIRouter(tags=["System"])


@router.get("/health")
def health(db: Db) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/capabilities")
def capabilities(model: Model, vision: Vision, settings: AppSettings) -> Capabilities:
    """Which AI features this server really has, so the interface never pretends."""
    return Capabilities(
        language_model=LanguageModelInfo(
            available=model is not None,
            provider=model.provider if model else None,
            model=model.model if model else None,
            online=model is not None and model.online,
        ),
        vision=VisionInfo(
            available=vision is not None,
            provider=vision.provider if vision else None,
            model=vision.model if vision else None,
        ),
        photos=PhotoLimits(max_mb=settings.max_image_mb, max_per_upload=MAX_FILES_PER_UPLOAD),
    )
