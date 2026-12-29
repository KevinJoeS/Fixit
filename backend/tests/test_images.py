import io

import pytest
from PIL import Image

from app.services.vision.base import Box, RawFinding
from tests.support import CHARGER_ANSWERS, fault, photo


def test_upload_stores_a_clean_copy_linked_to_the_device(api, storage):
    device = api.device()
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    exif[0x0112] = 6  # rotated by 90 degrees
    exif.get_ifd(0x8825)[1] = "N"  # GPS block
    uploaded = api.upload(device["id"], photo(exif=exif), view="front", name="C:\\Users\\asha\\IMG_1.jpeg")[0]
    assert uploaded["device_id"] == device["id"]
    assert uploaded["original_name"] == "IMG_1.jpeg"
    assert (uploaded["width"], uploaded["height"]) == (600, 900)
    assert uploaded["analysis"] is None

    served = api.get(f"/images/{uploaded['id']}/file")
    assert served.headers["content-type"] == "image/jpeg"
    assert "private" in served.headers["cache-control"]
    with Image.open(io.BytesIO(served.content)) as image:
        assert not image.getexif()
    assert b"PhoneMaker" not in served.content
    assert [item["id"] for item in api.get(f"/devices/{device['id']}/images")] == [uploaded["id"]]


@pytest.mark.parametrize(("kind", "name"), [("PNG", "a.png"), ("WEBP", "a.webp"), ("JPEG", "a.JPG")])
def test_every_listed_format_is_accepted(api, kind, name):
    assert api.upload(api.device()["id"], photo(kind), name=name)[0]["width"] == 900


def _gif() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (200, 200)).save(output, "GIF")
    return output.getvalue()


def _huge() -> bytes:
    output = io.BytesIO()
    Image.new("1", (8000, 7000)).save(output, "PNG")
    return output.getvalue()


@pytest.mark.parametrize(
    ("name", "data", "status"),
    [
        ("notes.txt", b"hello", 415),
        ("fake.jpg", b"<script>alert(1)</script>" * 50, 415),
        ("cut.jpg", photo()[:2000], 415),
        ("anim.png", _gif(), 415),
        ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", 415),
        ("tiny.png", photo("PNG", (40, 40)), 422),
        ("large.jpg", b"\xff" * (8 * 1024 * 1024 + 1), 413),
        ("pixels.png", _huge(), 413),
        ("empty.jpg", b"", 415),
    ],
)
def test_bad_files_are_rejected_and_nothing_is_kept(api, storage, name, data, status):
    device = api.device()
    before = len(list(storage.rglob("*.jpg")))
    files = [("files", ("good.jpg", photo(), "image/jpeg")), ("files", (name, data, "image/jpeg"))]
    result = api.call("POST", f"/devices/{device['id']}/images", status, files=files, data={"views": ["front", "back"]})
    assert name in result["message"]
    assert api.get(f"/devices/{device['id']}/images") == []
    assert len(list(storage.rglob("*.jpg"))) == before


def test_views_must_match_the_photos_and_the_category(api):
    device = api.device()["id"]
    files = [("files", ("a.jpg", photo(), "image/jpeg"))]
    api.call("POST", f"/devices/{device}/images", 422, files=files, data={"views": ["front", "back"]})
    api.call("POST", f"/devices/{device}/images", 422, files=files, data={"views": ["antenna"]})
    api.upload(device, *[photo(size=(100, 100))] * 11, expect=422)


def test_deleting_a_photo_removes_the_file(api, storage):
    uploaded = api.upload(api.device()["id"], photo())[0]
    files = set(storage.rglob("*.jpg"))
    api.call("DELETE", f"/images/{uploaded['id']}", 204)
    api.get(f"/images/{uploaded['id']}/file", expect=404)
    assert len(set(storage.rglob("*.jpg"))) == len(files) - 1


def test_without_a_vision_model_the_analysis_says_so(api):
    image = api.upload(api.device()["id"], photo())[0]
    analysis = api.post(f"/images/{image['id']}/analyze")["analysis"]
    assert analysis["status"] == "unavailable"
    assert analysis["findings"] == []
    assert "did not analyse" in analysis["summary"]


def test_a_finding_carries_everything_the_user_needs(api, vision):
    vision.findings = [
        RawFinding("cracked_screen", "visible", "A crack runs from the corner.", Box(0.1, 0.2, 0.3, 0.4))
    ]
    image = api.upload(api.device()["id"], photo(), view="screen")[0]
    analysis = api.post(f"/images/{image['id']}/analyze")["analysis"]
    assert analysis["status"] == "completed"
    assert vision.offered == ["cracked_screen"]
    finding = analysis["findings"][0]
    assert finding["label"] == "Cracked screen"
    assert finding["confidence"] is None and finding["confidence_note"]
    assert finding["location"] == {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4}
    for key in ("evidence", "consequences", "next_action", "uncertainty"):
        assert finding[key]
    assert any("battery health" in note for note in analysis["limitations"])


def test_a_failed_analysis_can_be_repeated(api, vision):
    image = api.upload(api.device()["id"], photo())[0]
    vision.fails = True
    assert api.post(f"/images/{image['id']}/analyze")["analysis"]["status"] == "failed"
    vision.fails = False
    assert api.post(f"/images/{image['id']}/analyze")["analysis"]["status"] == "completed"


def test_photo_evidence_reaches_the_diagnosis_and_a_rejected_finding_leaves_it(api, vision):
    vision.findings = [RawFinding("cracked_screen", "possible", "It resembles a crack.")]
    device = api.device()["id"]
    image = api.upload(device, photo())[0]
    session = api.start(device, "The screen flickers", image_ids=[image["id"]])
    assert session["images"][0]["id"] == image["id"]
    analysis = api.post(f"/images/{image['id']}/analyze")["analysis"]

    def photo_evidence() -> list[dict]:
        found = fault(api.get(f"/diagnosis/{session['id']}"), "display_panel_fault")["evidence"]
        return [item for item in found if item["source"] == "photo"]

    assert [item["strength"] for item in photo_evidence()] == [1]
    review = {"finding_id": analysis["findings"][0]["id"], "review": "confirmed"}
    api.post(f"/images/{image['id']}/review", review)
    assert [item["strength"] for item in photo_evidence()] == [2]
    api.post(f"/images/{image['id']}/review", {**review, "review": "rejected"})
    assert photo_evidence() == []
    api.post(f"/images/{image['id']}/review", {**review, "finding_id": "missing"}, expect=404)


def test_a_photo_can_join_a_check_that_is_already_running(api, vision):
    device = api.device()["id"]
    session = api.start(device)
    vision.findings = [RawFinding("port_damage", "visible", "A bent contact.")]
    image = api.upload(device, photo(), view="charging_port", session_id=session["id"])[0]
    assert image["session_id"] == session["id"]
    api.post(f"/images/{image['id']}/analyze")
    port = fault(api.get(f"/diagnosis/{session['id']}"), "charging_port_fault")
    assert [item["source"] for item in port["evidence"]] == ["photo"]
    other = api.device()["id"]
    api.upload(other, photo(), session_id=session["id"], expect=404)


def test_clear_swelling_in_a_photo_stops_the_session(api, vision):
    vision.findings = [RawFinding("battery_swelling", "visible", "The underside bulges.")]
    device = api.device()["id"]
    image = api.upload(device, photo(), view="back")[0]
    session = api.start(device, image_ids=[image["id"]])
    api.post(f"/images/{image['id']}/analyze")
    session = api.get(f"/diagnosis/{session['id']}")
    assert session["status"] == "safety_stopped"
    assert session["current_question"] is None
    assert [(alert["condition_key"], alert["severity"]) for alert in session["alerts"]] == [
        ("swollen_battery", "critical")
    ]


def test_clear_swelling_also_overrides_a_finished_session(api, vision):
    device = api.device()["id"]
    image = api.upload(device, photo(), view="back")[0]
    session = api.diagnosed(device, image_ids=[image["id"]])
    assert api.get(f"/diagnosis/{session['id']}/results")["steps"][0]["fault"]
    vision.findings = [RawFinding("battery_swelling", "visible", "The underside bulges.")]
    api.post(f"/images/{image['id']}/analyze")
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert results["session"]["status"] == "safety_stopped"
    assert all(step["fault"] is None for step in results["steps"])
    assert all(not item["next_steps"] for item in results["session"]["faults"])


def test_possible_swelling_brings_the_safety_question_back(api, vision):
    vision.findings = [RawFinding("battery_swelling", "possible", "It resembles swelling.")]
    device = api.device()["id"]
    image = api.upload(device, photo(), view="back")[0]
    session = api.start(device, image_ids=[image["id"]])
    session = api.answer(session["id"], "safety_screen", "none")
    assert session["current_question"]["key"] != "safety_screen"

    api.post(f"/images/{image['id']}/analyze")
    session = api.get(f"/diagnosis/{session['id']}")
    assert session["current_question"]["key"] == "safety_screen"
    assert "swollen battery" in session["current_question"]["reason"]
    assert [alert["severity"] for alert in session["alerts"]] == ["caution"]

    session = api.answer(session["id"], "safety_screen", "none")
    assert session["status"] == "in_progress"
    assert session["alerts"][0]["resolved_at"]
    session = api.run(session, CHARGER_ANSWERS)
    assert session["status"] == "completed"


def test_confirming_possible_swelling_is_critical_and_rejecting_it_closes_the_caution(api, vision):
    vision.findings = [RawFinding("battery_swelling", "possible", "It resembles swelling.")]
    device = api.device()["id"]
    image = api.upload(device, photo(), view="back")[0]
    finding = api.post(f"/images/{image['id']}/analyze")["analysis"]["findings"][0]["id"]
    caution = api.get(f"/devices/{device}")["open_alerts"]
    assert [a["severity"] for a in caution] == ["caution"]
    assert caution[0]["title"] == "Check for this: possible swollen battery"
    assert "until you have looked at it yourself" in caution[0]["message"]
    api.post(f"/images/{image['id']}/review", {"finding_id": finding, "review": "rejected"})
    assert api.get(f"/devices/{device}")["open_alerts"] == []
    api.post(f"/images/{image['id']}/review", {"finding_id": finding, "review": "confirmed"})
    critical = api.get(f"/devices/{device}")["open_alerts"]
    assert [(a["severity"], a["title"]) for a in critical] == [("critical", "Possible swollen battery")]
