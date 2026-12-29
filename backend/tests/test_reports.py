import io
import re

from pypdf import PdfReader

from app.services.vision.base import Box, RawFinding
from tests.support import CHARGER_ANSWERS, photo


def _text(pdf: bytes) -> str:
    return re.sub(r"\s+", " ", " ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages))


def _full_report(api, vision) -> dict:
    device = api.device(usage_notes="Used for accounting work")["id"]
    vision.findings = [RawFinding("port_damage", "possible", "Dark debris sits in the port.", Box(0.4, 0.4, 0.2, 0.2))]
    image = api.upload(device, photo(), view="charging_port")[0]
    api.post(f"/images/{image['id']}/analyze")
    session = api.run(api.start(device, image_ids=[image["id"]]), CHARGER_ANSWERS)
    body = {
        "session_id": session["id"],
        "repair_cost": {"amount": 1500, "source": "technician_quote"},
        "replacement_cost": {"amount": 45000, "source": "seen_price"},
        "parts_availability": "available",
    }
    api.post("/repair-assessment", body, expect=201)
    return api.post("/reports/generate", {"session_id": session["id"]}, expect=201)


def test_separate_damage_has_its_own_place_from_the_results_to_the_pdf(api, vision):
    """A cracked screen needs a repair, but it does not explain why the laptop will not charge."""
    device = api.device()["id"]
    vision.findings = [RawFinding("cracked_screen", "visible", "Lines run across the glass.")]
    image = api.upload(device, photo(), view="screen")[0]
    api.post(f"/images/{image['id']}/analyze")
    session = api.diagnosed(device, image_ids=[image["id"]])
    assert session["faults"][0]["key"] == "charger_fault"
    assert [fault["key"] for fault in session["faults"] if not fault["explains_problem"]] == ["display_panel_fault"]
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert "A photo also shows separate damage: display panel damage." in results["summary"]
    assert "Display panel damage" in {step["fault"] for step in results["steps"]}
    reasons = api.post("/repair-assessment/preview", {"session_id": session["id"]})["reasons"]
    assert any("separate damage" in reason for reason in reasons)
    report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
    text = _text(api.get(f"/reports/{report['id']}/download").content)
    assert text.count("It is not a known cause of the reported problem.") == 1


def test_the_pdf_contains_every_required_section(api, vision):
    report = _full_report(api, vision)
    response = api.get(f"/reports/{report['id']}/download")
    assert response.headers["content-type"] == "application/pdf"
    assert re.search(
        r'filename="FixIt-Lenovo-ThinkPad-E14-\d{4}-\d\d-\d\d\.pdf"', response.headers["content-disposition"]
    )
    reader = PdfReader(io.BytesIO(response.content))
    text = _text(response.content)
    assert sum(len(page.images) for page in reader.pages) == 1
    expected = [
        "FixIt",
        "Asha Rao",  # owner
        "Lenovo ThinkPad E14",
        "My laptop is not charging any more.",  # the problem in the user's words
        "Laptop is not charging",  # symptom
        "Damaged port",  # visual finding
        "Dark debris sits in the port.",
        "Does another appliance work in the same wall socket?",  # questions and answers
        "Yes, it works",
        "Faulty or underpowered charger",  # faults and evidence
        "The laptop works normally with a different compatible charger.",
        "Replace the charger with one that matches",  # repair option
        "INR 1,500",
        "INR 45,000",
        "Expected useful life",  # comparison
        "Repair recommended",
        "No danger signs were reported during this check.",
        "Can you test my charger's output before I buy a new one?",
        "2 kg",
        "AI-assisted preliminary assessment",
        "not a certified technician's diagnosis",
    ]
    assert [item for item in expected if item not in text] == []


def test_the_report_is_a_frozen_copy(api, vision):
    report = _full_report(api, vision)
    snapshot = report["snapshot"]
    assert "storage_key" not in str(snapshot)
    api.call("PUT", "/profile", json={"name": "New Name", "currency": "EUR"})
    api.answer(report["session_id"], "other_charger", "same")
    assert api.get(f"/reports/{report['id']}")["snapshot"] == snapshot
    assert [item["id"] for item in api.get("/reports")] == [report["id"]]


def test_a_safety_report_leads_with_the_warning(api):
    session = api.start(api.device()["id"], "The battery is swollen")
    report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
    text = _text(api.get(f"/reports/{report['id']}/download").content)
    assert "do not charge it again" in text
    warning = text.index("Safety warning: possible swollen battery")
    assert warning < text.index("Final recommendation Professional inspection required") < text.index("Asha Rao")
    assert "Try another compatible charger" not in text
    assert "No saving is estimated" in text


def test_page_list_and_pdf_show_the_same_conclusion(api):
    """With an open alert, after it was closed, and without any costs."""
    device = api.device()["id"]
    stopped = api.start(device, "There is smoke coming out of the vents")
    report = api.post("/reports/generate", {"session_id": stopped["id"]}, expect=201)
    conclusion = report["snapshot"]["recommendation"]
    assert conclusion["headline"] == "Professional inspection required"
    assert api.get("/reports")[0]["outcome"] == conclusion["outcome"] == "professional_inspection_required"
    assert "Final recommendation Professional inspection required" in _text(
        api.get(f"/reports/{report['id']}/download").content
    )

    api.post(f"/safety-alerts/{stopped['alerts'][0]['id']}/resolve", {"reason": "mistake"})
    finished = api.diagnosed(device)
    for session, reason in ((stopped, "a new check can look for the cause"), (finished, "No repair or replacement")):
        report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
        assert report["outcome"] is None and reason in report["snapshot"]["recommendation"]["reasons"][0]
        assert "Final recommendation No repair decision yet" in _text(
            api.get(f"/reports/{report['id']}/download").content
        )


def test_an_alert_overrides_a_recommendation_that_was_saved_before_it(api, vision):
    earlier = _full_report(api, vision)
    assert earlier["snapshot"]["assessment"]["outcome"] == "repair_recommended"
    api.start(earlier["device_id"], "The battery is swollen")
    report = api.post("/reports/generate", {"session_id": earlier["session_id"]}, expect=201)
    assert report["snapshot"]["assessment"]["outcome"] == "professional_inspection_required"
    text = _text(api.get(f"/reports/{report['id']}/download").content)
    assert "Final recommendation Professional inspection required" in text
    assert "Repair recommended" not in text and "Replace the charger" not in text
    assert "Follow the safety warning on the first page." in text
    assert "INR 1,500" in text  # The costs themselves are still the user's own facts.


def test_saved_costs_keep_their_currency(api, vision):
    """FixIt knows no exchange rates, so an amount in rupees must never turn into one in euros."""
    earlier = _full_report(api, vision)
    api.call("PUT", "/profile", json={"name": "Asha Rao", "currency": "EUR"})
    report = api.post("/reports/generate", {"session_id": earlier["session_id"]}, expect=201)
    text = _text(api.get(f"/reports/{report['id']}/download").content)
    assert "INR 1,500" in text and "EUR" not in text


def test_unusual_text_and_missing_photos_do_not_break_the_pdf(api, storage):
    api.call("PUT", "/profile", json={"name": "Zoë Łukasz <b>&amp;", "currency": "INR"})
    device = api.device(brand="Ünïcode & Co <i>", model="X" * 120, usage_notes="Line one\nLine two " + "word " * 180)[
        "id"
    ]
    image = api.upload(device, photo())[0]
    session = api.diagnosed(device, image_ids=[image["id"]])
    for path in storage.rglob("*.jpg"):
        path.unlink()
    report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
    text = _text(api.get(f"/reports/{report['id']}/download").content)
    assert "Zoë Łukasz <b>&amp;" in text


def test_reports_need_a_finished_session_and_a_matching_assessment(api):
    device = api.device()["id"]
    api.post("/reports/generate", {"session_id": api.start(device)["id"]}, expect=409)
    first, second = api.diagnosed(device), api.diagnosed(device)
    assessment = api.post("/repair-assessment", {"session_id": first["id"]}, expect=201)
    api.post("/reports/generate", {"session_id": second["id"], "assessment_id": assessment["id"]}, expect=404)


def test_deleting_the_device_removes_its_reports(api, storage, vision):
    report = _full_report(api, vision)
    before = len(list(storage.rglob("*.pdf")))
    api.call("DELETE", f"/devices/{report['device_id']}", 204)
    api.get(f"/reports/{report['id']}", expect=404)
    assert len(list(storage.rglob("*.pdf"))) == before - 1
