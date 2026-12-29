"""Private file storage for uploads and reports. Files are only ever served through authorised routes."""

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import InvalidInput, PayloadTooLarge, UnsupportedMedia

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 50_000_000
MAX_STORED_EDGE = 3000
MIN_EDGE = 64


@dataclass(frozen=True)
class CleanImage:
    data: bytes
    width: int
    height: int


def clean_image(filename: str, data: bytes, max_bytes: int) -> CleanImage:
    """Checks an upload by decoding it, then re-encodes it.

    Re-encoding drops all metadata, including the GPS position that phones add.
    """
    name = Path(filename).name or "photo"
    if len(data) > max_bytes:
        raise PayloadTooLarge(f"{name} is larger than {max_bytes // (1024 * 1024)} MB. Choose a smaller photo.")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise UnsupportedMedia(f"{name} is not a JPG, PNG or WEBP file.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ALLOWED_FORMATS:
                raise UnsupportedMedia(f"{name} is not a JPG, PNG or WEBP file.")
            if image.width * image.height > MAX_PIXELS:
                raise PayloadTooLarge(f"{name} has too many pixels. Choose a photo under 50 megapixels.")
            if min(image.size) < MIN_EDGE:
                raise InvalidInput(f"{name} is too small to show any detail.")
            upright = ImageOps.exif_transpose(image)
            if upright.mode in {"RGBA", "LA", "P"}:
                rgba = upright.convert("RGBA")
                flat = Image.new("RGB", rgba.size, "white")
                flat.paste(rgba, mask=rgba.getchannel("A"))
            else:
                flat = upright.convert("RGB")
            flat.thumbnail((MAX_STORED_EDGE, MAX_STORED_EDGE))
            output = io.BytesIO()
            flat.save(output, "JPEG", quality=90, optimize=True)
            return CleanImage(output.getvalue(), flat.width, flat.height)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise UnsupportedMedia(f"{name} could not be read as an image. It may be damaged.") from exc


class FileStore:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Storage key points outside the storage folder")
        return path

    def save(self, folder: str, extension: str, data: bytes) -> str:
        key = f"{folder}/{uuid.uuid4().hex}{extension}"
        path = self.path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def delete(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)
