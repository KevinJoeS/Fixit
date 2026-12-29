"""Image checks and resizing with OpenCV, before any model sees the photo."""

import math

import cv2
import numpy as np

from app.services.vision.base import PreparedImage, VisionError

# Small enough that vision models do not resize it again, which keeps returned coordinates exact.
MAX_EDGE = 1568
MAX_PATCHES = 1568
PATCH = 28

_BLUR_LIMIT = 60.0
_DARK_LIMIT = 45.0
_BRIGHT_LIMIT = 225.0


def _fits(width: int, height: int) -> bool:
    columns, rows = math.ceil(width / PATCH), math.ceil(height / PATCH)
    return columns * PATCH <= MAX_EDGE and rows * PATCH <= MAX_EDGE and columns * rows <= MAX_PATCHES


def target_size(width: int, height: int) -> tuple[int, int]:
    if _fits(width, height):
        return width, height
    low, high = 0.0, 1.0
    for _ in range(30):
        middle = (low + high) / 2
        if _fits(max(1, round(width * middle)), max(1, round(height * middle))):
            low = middle
        else:
            high = middle
    return max(1, round(width * low)), max(1, round(height * low))


def quality_notes(rgb: np.ndarray) -> list[str]:
    height, width = rgb.shape[:2]
    notes = []
    if min(height, width) < 400:
        notes.append("The photo is small, so fine damage may not show. A larger photo would help.")
    scale = min(1.0, 800 / max(height, width))
    small = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else rgb
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    if cv2.Laplacian(gray, cv2.CV_64F).var() < _BLUR_LIMIT:
        notes.append("The photo looks blurred or has little detail. Hold the camera steady and tap to focus.")
    brightness = float(gray.mean())
    if brightness < _DARK_LIMIT:
        notes.append("The photo is dark. Retake it in brighter, even light.")
    elif brightness > _BRIGHT_LIMIT:
        notes.append("The photo is overexposed. Retake it without flash or direct light.")
    return notes


def prepare(data: bytes) -> PreparedImage:
    decoded = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if decoded is None:
        raise VisionError("The image could not be decoded")
    rgb = cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB)
    notes = quality_notes(rgb)
    height, width = rgb.shape[:2]
    new_width, new_height = target_size(width, height)
    if (new_width, new_height) != (width, height):
        rgb = cv2.resize(rgb, (new_width, new_height), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise VisionError("The image could not be encoded")
    return PreparedImage(encoded.tobytes(), "image/jpeg", rgb, new_width, new_height, notes)
