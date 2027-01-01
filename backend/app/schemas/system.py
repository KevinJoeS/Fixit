from app.schemas.common import OutModel


class LanguageModelInfo(OutModel):
    available: bool
    provider: str | None
    model: str | None
    online: bool


class VisionInfo(OutModel):
    available: bool
    provider: str | None
    model: str | None


class PhotoLimits(OutModel):
    max_mb: int
    max_per_upload: int


class Capabilities(OutModel):
    language_model: LanguageModelInfo
    vision: VisionInfo
    photos: PhotoLimits
