"""Image preparation and the vision providers."""

import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from app.core.config import get_settings
from app.services.images import WITHHELD
from app.services.vision import registry
from app.services.vision.base import RawFinding, VisionError
from app.services.vision.clip_provider import ClipVision, model_files_present
from app.services.vision.preprocess import PATCH, prepare, target_size
from tests.support import photo

CLIP_FILES = get_settings().clip_model_dir


def _jpeg(pixels: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(pixels.astype(np.uint8)).save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


@pytest.mark.parametrize("size", [(4000, 3000), (3000, 4000), (5000, 700), (1568, 1568), (640, 480)])
def test_photos_are_scaled_to_what_the_model_really_sees(size):
    width, height = target_size(*size)
    columns, rows = -(-width // PATCH), -(-height // PATCH)
    assert columns * rows <= 1568 and max(columns, rows) * PATCH <= 1568
    assert abs(width / height - size[0] / size[1]) < 0.02 * size[0] / size[1]
    if size == (640, 480):
        assert (width, height) == size  # never enlarged


def test_photo_quality_is_reported():
    noise = np.random.default_rng(1).integers(0, 255, (900, 1200, 3))
    assert prepare(_jpeg(noise)).quality_notes == []
    assert any("dark" in note for note in prepare(_jpeg(noise * 0.1)).quality_notes)
    assert any("overexposed" in note for note in prepare(_jpeg(235 + noise * 0.05)).quality_notes)
    assert any("small" in note for note in prepare(_jpeg(noise[:300, :300])).quality_notes)
    blurred = Image.fromarray(noise.astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))
    assert any("blurred" in note for note in prepare(_jpeg(np.asarray(blurred))).quality_notes)


def test_a_damaged_file_is_an_error_and_not_a_result():
    with pytest.raises(VisionError):
        prepare(b"not an image")


@pytest.mark.parametrize(
    "text",
    [
        "The main board is burnt.",
        "This shows poor battery health.",
        "There is an electrical fault near the port.",
        "Remove the back cover to see the crack.",
        "Swap the battery and the bulge will go.",
        "A failed graphics chip causes these lines.",
    ],
)
def test_vision_text_cannot_claim_internal_faults_or_give_instructions(api, vision, text):
    vision.findings, vision.summary = [RawFinding("cracked_screen", "visible", text)], text
    image = api.upload(api.device()["id"], photo())[0]
    analysis = api.post(f"/images/{image['id']}/analyze")["analysis"]
    assert analysis["summary"] == analysis["findings"][0]["evidence"] == WITHHELD
    assert analysis["findings"][0]["label"] == "Cracked screen"  # the reviewed wording stays


def test_vision_text_that_describes_damage_is_kept(api, vision):
    text = "A crack runs from the top left corner, and the battery compartment looks flat."
    vision.findings = [RawFinding("cracked_screen", "visible", text)]
    image = api.upload(api.device()["id"], photo())[0]
    assert api.post(f"/images/{image['id']}/analyze")["analysis"]["findings"][0]["evidence"] == text


def test_the_provider_follows_the_settings(tmp_path):
    def build(**changes):
        return registry.build_vision_provider(get_settings().model_copy(update=changes))

    assert build(vision_provider="none") is None
    assert build(vision_provider="auto", clip_model_dir=tmp_path) is None
    with pytest.raises(VisionError, match="missing"):
        build(vision_provider="clip", clip_model_dir=tmp_path)


@pytest.mark.clip
@pytest.mark.skipif(not model_files_present(CLIP_FILES), reason="run: python -m app.cli fetch-clip")
def test_the_local_model_runs_and_never_claims_certainty(laptop):
    """A smoke test on drawings. It says nothing about accuracy on real damage."""
    provider = ClipVision(CLIP_FILES, get_settings().clip_threshold)
    for view in laptop.image_views:
        candidates = [laptop.damage_class(key) for key in view.damage]
        result = provider.analyse(prepare(photo()), device_name="Laptop", view=view, candidates=candidates)
        assert {item.damage_class for item in result.findings} <= set(view.damage)
        assert all((i.certainty, i.confidence, i.box) == ("possible", None, None) for i in result.findings)
        assert result.summary
