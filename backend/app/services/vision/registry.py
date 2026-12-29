"""Chooses the vision provider from the settings."""

import logging
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.vision.base import VisionProvider
from app.services.vision.clip_provider import ClipVision, model_files_present

logger = logging.getLogger(__name__)


def build_vision_provider(settings: Settings) -> VisionProvider | None:
    choice = settings.vision_provider
    if choice == "none":
        return None
    if choice == "clip" or model_files_present(settings.clip_model_dir):
        return ClipVision(settings.clip_model_dir, settings.clip_threshold)
    logger.warning("No vision provider is available. Photos will be stored but not analysed.")
    return None


@lru_cache
def get_vision_provider() -> VisionProvider | None:
    return build_vision_provider(get_settings())
