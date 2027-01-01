"""Helpers shared by the tests."""

from __future__ import annotations

import io
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.ai.llm import LLMError
from app.services.vision.base import RawFinding, VisionError, VisionOutput

DEVICE = {
    "category": "laptop",
    "brand": "Lenovo",
    "model": "ThinkPad E14",
    "purchase_year": 2023,
    "condition": "good",
    "warranty_status": "expired",
    "usage_profile": "office",
    "specifications": {"operating_system": "Windows 11", "processor": "Intel Core i5-1135G7", "ram_gb": 16},
}
NOT_CHARGING = "My laptop is not charging any more."
# What a user with a broken charger would answer.
CHARGER_ANSWERS = {
    "charge_ceiling": "no",
    "charger_light": "dark",
    "outlet_check": "works",
    "cable_condition": "fine",
    "plug_fit": "firm",
    "other_charger": "works",
    "runs_plugged_in": "no",
    "battery_health": "good",
    "power_reset": "same",
}


class Api:
    """A client that checks the status of every response."""

    def __init__(self, client: TestClient):
        self.client = client

    def call(self, method: str, path: str, expect: int = 200, **kwargs: Any) -> Any:
        response = self.client.request(method, f"/api{path}", **kwargs)
        assert response.status_code == expect, f"{method} {path}: {response.status_code} {response.text}"
        if not response.content:
            return None
        is_json = "application/json" in response.headers.get("content-type", "")
        return response.json() if is_json else response

    def get(self, path: str, expect: int = 200, **kwargs: Any) -> Any:
        return self.call("GET", path, expect, **kwargs)

    def post(self, path: str, body: Any = None, expect: int = 200, **kwargs: Any) -> Any:
        return self.call("POST", path, expect, json=body, **kwargs)

    # Shortcuts for the common flows

    def device(self, **changes: Any) -> dict[str, Any]:
        return self.post("/devices", {**DEVICE, **changes}, expect=201)

    def upload(
        self,
        device_id: str,
        *photos: bytes,
        view: str = "screen",
        name: str = "photo.jpg",
        session_id: str | None = None,
        expect: int = 201,
    ) -> Any:
        files = [("files", (name, data, "image/jpeg")) for data in photos]
        data = {"views": [view] * len(photos), **({"session_id": session_id} if session_id else {})}
        return self.call("POST", f"/devices/{device_id}/images", expect, files=files, data=data)

    def start(self, device_id: str, description: str = NOT_CHARGING, **extra: Any) -> dict[str, Any]:
        return self.post("/diagnosis/start", {"device_id": device_id, "description": description, **extra}, expect=201)

    def answer(self, session_id: str, key: str, *values: str, expect: int = 200) -> dict[str, Any]:
        return self.post(f"/diagnosis/{session_id}/answer", {"question_key": key, "values": list(values)}, expect)

    def run(
        self, session: dict[str, Any], answers: dict[str, str], *, screen: tuple[str, ...] = ("none",)
    ) -> dict[str, Any]:
        """Answers every question the way the given user would, until the session ends."""
        for _ in range(30):
            question = session["current_question"]
            if question is None:
                return session
            key = question["key"]
            values = screen if key == "safety_screen" else (answers.get(key, "unsure"),)
            session = self.answer(session["id"], key, *values)
        raise AssertionError("the session did not end")

    def diagnosed(self, device_id: str | None = None, **extra: Any) -> dict[str, Any]:
        """A finished session with a supported charger fault."""
        device_id = device_id or self.device()["id"]
        return self.run(self.start(device_id, **extra), CHARGER_ANSWERS)


class FakeVision:
    """Stands in for a vision model. The test decides what it reports."""

    provider = "fake"
    model = "fake-vision"
    confidence_note = "The test model gives no score."

    def __init__(self) -> None:
        self.findings: list[RawFinding] = []
        self.summary = "The test model looked at this photo."
        self.fails = False
        self.offered: list[str] = []

    def analyse(self, image, *, device_name, view, candidates) -> VisionOutput:
        self.offered = [item.key for item in candidates]
        if self.fails:
            raise VisionError("out of order")
        return VisionOutput(findings=self.findings, summary=self.summary)


class FakeModel:
    """Stands in for a language model. The test decides what it writes."""

    provider = "fake"
    model = "fake-model"

    def __init__(self, text: str = "", output: Any = None, online: bool = False):
        self.online = online
        self.reply = text
        self.output = output
        self.calls: list[tuple[str, Any]] = []

    def text(self, *, system: str, content: str, effort: str = "low") -> str:
        self.calls.append(("text", content))
        if not self.reply:
            raise LLMError("no reply")
        return self.reply

    def structured(self, *, system: str, content: Any, schema: Any, effort: str = "low") -> Any:
        self.calls.append(("structured", content))
        if self.output is None:
            raise LLMError("no output")
        return schema.model_validate(self.output)


def photo(kind: str = "JPEG", size: tuple[int, int] = (900, 600), **save: Any) -> bytes:
    """A plain drawing of a laptop. It only exercises the upload path and shows no real damage."""
    image = Image.new("RGBA" if kind in {"PNG", "WEBP"} else "RGB", size, "#dfe5e2")
    draw = ImageDraw.Draw(image)
    width, height = size
    draw.rectangle((width * 0.2, height * 0.1, width * 0.8, height * 0.6), fill="#23302d", outline="#0f1715", width=4)
    draw.polygon(
        [
            (width * 0.2, height * 0.62),
            (width * 0.8, height * 0.62),
            (width * 0.92, height * 0.9),
            (width * 0.08, height * 0.9),
        ],
        fill="#8b9793",
    )
    output = io.BytesIO()
    image.save(output, kind, **save)
    return output.getvalue()


def fault(session: dict[str, Any], key: str) -> dict[str, Any]:
    return next(item for item in session["faults"] if item["key"] == key)
