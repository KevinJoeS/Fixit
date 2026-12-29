"""Every route that takes an id, checked with ids that do not exist, and the photo store."""

import re
import uuid

import pytest

from app.main import app
from tests.support import DEVICE, photo

ROUTES = [(method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item]
# A valid body for each route that needs one, so only the unknown id can cause a refusal.
BODIES = {
    ("PUT", "/api/devices/{device_id}"): {"json": DEVICE},
    ("POST", "/api/devices/{device_id}/usage"): {"json": {"event": "repaired", "occurred_on": "2026-01-01"}},
    ("POST", "/api/devices/{device_id}/images"): {
        "files": [("files", ("a.jpg", photo(), "image/jpeg"))],
        "data": {"views": ["screen"]},
    },
    ("POST", "/api/safety-alerts/{alert_id}/resolve"): {"json": {"reason": "inspected"}},
    ("POST", "/api/images/{image_id}/review"): {"json": {"finding_id": "x", "review": "confirmed"}},
    ("POST", "/api/diagnosis/{session_id}/answer"): {"json": {"question_key": "safety_screen", "values": ["none"]}},
    ("POST", "/api/diagnosis/{session_id}/explain"): {"json": {"message": "What does this mean?"}},
}


@pytest.mark.parametrize(("method", "path"), [route for route in ROUTES if "{" in route[1]])
def test_unknown_ids_are_not_found(api, method, path):
    url = re.sub(r"\{\w+\}", str(uuid.uuid4()), path.removeprefix("/api"))
    api.call(method, url, 404, **BODIES.get((method, path), {}))


def test_ids_inside_a_body_are_checked_too(api):
    missing = str(uuid.uuid4())
    api.post("/diagnosis/start", {"device_id": missing, "description": "It does not charge"}, expect=404)
    for path in ("/repair-assessment", "/repair-assessment/preview", "/reports/generate"):
        api.post(path, {"session_id": missing}, expect=404)
    device = api.device()["id"]
    body = {"device_id": device, "description": "It does not charge", "image_ids": [missing]}
    api.post("/diagnosis/start", body, expect=422)
    api.upload(device, photo(), session_id=missing, expect=404)
    session = api.diagnosed(device)
    api.post("/reports/generate", {"session_id": session["id"], "assessment_id": missing}, expect=404)


def test_photos_and_reports_of_another_device_cannot_be_mixed_in(api):
    first, second = api.device()["id"], api.device()["id"]
    image = api.upload(first, photo())[0]
    body = {"device_id": second, "description": "It does not charge", "image_ids": [image["id"]]}
    api.post("/diagnosis/start", body, expect=422)


def test_a_photo_cannot_be_read_from_outside_the_store(api, storage):
    outside = storage.parent / "fixit-outside.txt"
    outside.write_text("private")
    try:
        for name in ("../fixit-outside.txt", "..%2Ffixit-outside.txt", "%2e%2e/fixit-outside.txt"):
            response = api.client.get(f"/api/images/{name}/file")
            assert response.status_code in {404, 422} and "private" not in response.text
    finally:
        outside.unlink()
