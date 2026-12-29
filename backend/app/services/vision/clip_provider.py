"""Zero-shot damage screening with a pretrained CLIP model that runs on this machine.

CLIP scores how well a photo matches a sentence. For each damage type this
compares sentences that describe the damage with sentences that describe an
intact part. It has not been trained or tested on device damage, so every match
is reported as "possible" and never with a confidence figure.
"""

from __future__ import annotations

import threading
from pathlib import Path

import cv2
import numpy as np

from app.diagnostic_rules.loader import DamageClass, ImageView
from app.services.vision.base import PreparedImage, RawFinding, VisionError, VisionOutput

VISION_FILE = "vision_model_quantized.onnx"
TEXT_FILE = "text_model_quantized.onnx"
TOKENIZER_FILE = "tokenizer.json"

_SIZE = 224
_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
_STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
_LOGIT_SCALE = 100.0
_SAME_FIT_MARGIN = 0.01
_OTHER_SCENE_MARGIN = 0.02
_OTHER_SCENES = [
    "a photo of a person",
    "a photo of food",
    "a photo of a landscape",
    "a photo of an animal",
    "a blank image",
]


def model_files_present(folder: Path) -> bool:
    return all((folder / name).is_file() for name in (VISION_FILE, TEXT_FILE, TOKENIZER_FILE))


def _normalise(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


class ClipVision:
    provider = "clip"
    model = "clip-vit-base-patch16 (quantised)"
    confidence_note = "This model's similarity score is not calibrated, so FixIt shows no confidence figure."

    def __init__(self, folder: Path, threshold: float):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if not model_files_present(folder):
            raise VisionError(f"The CLIP model files are missing from {folder}")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        providers = ["CPUExecutionProvider"]
        self._vision = ort.InferenceSession(str(folder / VISION_FILE), options, providers=providers)
        self._text = ort.InferenceSession(str(folder / TEXT_FILE), options, providers=providers)
        self._tokenizer = Tokenizer.from_file(str(folder / TOKENIZER_FILE)).compile()
        self._threshold = threshold
        self._cache: dict[tuple[str, ...], np.ndarray] = {}
        self._lock = threading.Lock()

    def _embed_text(self, sentence: str) -> np.ndarray:
        ids = np.array([self._tokenizer.encode(sentence).ids], dtype=np.int64)
        return _normalise(self._text.run(None, {"input_ids": ids})[0])[0]

    def _concept(self, sentences: list[str]) -> np.ndarray:
        """One averaged vector for several phrasings of the same idea."""
        key = tuple(sentences)
        with self._lock:
            if key not in self._cache:
                self._cache[key] = _normalise(np.mean([self._embed_text(text) for text in sentences], axis=0))
            return self._cache[key]

    def _embed_image(self, rgb: np.ndarray) -> np.ndarray:
        height, width = rgb.shape[:2]
        scale = _SIZE / min(height, width)
        resized = cv2.resize(
            rgb, (max(_SIZE, round(width * scale)), max(_SIZE, round(height * scale))), interpolation=cv2.INTER_AREA
        )
        top, left = (resized.shape[0] - _SIZE) // 2, (resized.shape[1] - _SIZE) // 2
        crop = resized[top : top + _SIZE, left : left + _SIZE].astype(np.float32) / 255
        pixels = ((crop - _MEAN) / _STD).transpose(2, 0, 1)[None].astype(np.float32)
        return _normalise(self._vision.run(None, {"pixel_values": pixels})[0])[0]

    def damage_score(self, image_vector: np.ndarray, item: DamageClass) -> float:
        """How much closer the photo is to 'damaged' than to 'intact', from 0 to 1. Not a probability."""
        assert item.clip is not None
        pair = np.stack([self._concept(item.clip.damaged), self._concept(item.clip.intact)]) @ image_vector
        weights = np.exp(_LOGIT_SCALE * (pair - pair.max()))
        return float(weights[0] / weights.sum())

    def analyse(
        self, image: PreparedImage, *, device_name: str, view: ImageView, candidates: list[DamageClass]
    ) -> VisionOutput:
        name = device_name.lower()
        try:
            vector = self._embed_image(image.pixels)
            expected = [f"a photo of a {name}", f"a close-up photo of a {name}", f"a {name} {view.label.lower()}"]
            device = max(float(self._concept([scene]) @ vector) for scene in expected)
            other = max(float(self._concept([scene]) @ vector) for scene in _OTHER_SCENES)
            matches = self._matches(vector, candidates)
        except Exception as exc:  # onnxruntime raises its own untyped errors
            raise VisionError("The local vision model failed") from exc

        if other - device >= _OTHER_SCENE_MARGIN:
            return VisionOutput(
                findings=[],
                summary=f"This photo does not look like a {name}, so FixIt did not check it for damage.",
                limitations=["This model can misjudge close-ups. Take the photo from further back and try again."],
            )
        findings = [
            RawFinding(
                damage_class=item.key,
                certainty="possible",
                evidence=f"The photo matches a description of this damage more closely than one of an intact {name}.",
            )
            for item in matches
        ]
        summary = (
            "The photo resembles the damage listed here. Please check it against the device."
            if findings
            else "The photo did not match any of the damage types FixIt checks for in this view."
        )
        return VisionOutput(
            findings=findings,
            summary=summary,
            limitations=[
                "This model compares the whole photo with short descriptions. It cannot say where the damage is.",
                "It has not been tested on photos of damaged devices. Check every finding yourself.",
            ],
        )

    def _matches(self, vector: np.ndarray, candidates: list[DamageClass]) -> list[DamageClass]:
        """Any damage raises every damage score a little, so a type must also be close to the best-fitting one."""
        scored = [
            (float(self._concept(item.clip.damaged) @ vector), item)
            for item in candidates
            if item.clip and self.damage_score(vector, item) >= self._threshold
        ]
        if not scored:
            return []
        best = max(score for score, _ in scored)
        return [item for score, item in scored if best - score <= _SAME_FIT_MARGIN]
