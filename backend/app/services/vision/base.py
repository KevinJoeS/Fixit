"""The vision interface. Any model that can fill in `VisionOutput` can be plugged in."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

import numpy as np

from app.diagnostic_rules.loader import DamageClass, ImageView


class VisionError(Exception):
    """The provider could not analyse the image."""


@dataclass(frozen=True)
class PreparedImage:
    data: bytes  # JPEG, sized so that no provider resizes it again
    media_type: str
    pixels: np.ndarray  # RGB, uint8
    width: int
    height: int
    quality_notes: list[str]


@dataclass(frozen=True)
class Box:
    """A region as fractions of the image, from the top left."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class RawFinding:
    damage_class: str
    # "visible": clearly seen. "possible": it may be there, and someone should look.
    certainty: Literal["visible", "possible"]
    evidence: str
    box: Box | None = None
    # Only for models with calibrated scores. Leave it empty otherwise.
    confidence: float | None = None


@dataclass(frozen=True)
class VisionOutput:
    findings: list[RawFinding]
    summary: str
    limitations: list[str] = field(default_factory=list)


class VisionProvider(Protocol):
    provider: str
    model: str
    # Shown beside findings that carry no confidence score.
    confidence_note: str

    def analyse(
        self, image: PreparedImage, *, device_name: str, view: ImageView, candidates: list[DamageClass]
    ) -> VisionOutput: ...
