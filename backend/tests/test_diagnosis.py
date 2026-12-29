"""Diagnostic sessions through the API."""

from sqlalchemy import select

from app.models import DiagnosticEvidence, DiagnosticRule
from tests.support import CHARGER_ANSWERS, fault


def test_a_full_session_explains_its_result(api):
    session = api.start(api.device()["id"])
    assert session["problem"]["title"] == "Laptop is not charging"
    assert session["problem"]["symptoms"][0]["quote"] == "My laptop is not charging any more"
    assert session["questions_left_at_most"] > 1
    assert "whether another compatible charger works" in session["missing_information"]

    session = api.run(session, CHARGER_ANSWERS)
    assert session["status"] == "completed" and session["finished_at"]
    charger = fault(session, "charger_fault")
    assert charger["status"] == "supported"
    assert "The laptop works normally with a different compatible charger." in [
        e["statement"] for e in charger["evidence"]
    ]
    assert fault(session, "outlet_problem")["status"] == "ruled_out"

    results = api.get(f"/diagnosis/{session['id']}/results")
    assert results["final"] and results["summary_method"] == "rules"
    assert "faulty or underpowered charger" in results["summary"]
    assert results["steps"][0]["fault"] == charger["name"]
    assert "not a certified technician's diagnosis" in results["disclaimer"]
    assert "No photos were part of this check." in results["uncertainties"]


def test_results_exist_before_the_end_but_are_marked_as_not_final(api):
    session = api.start(api.device()["id"])
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert not results["final"]


def test_evidence_points_at_the_rule_version_that_produced_it(api, db):
    api.diagnosed()
    rows = list(db.scalars(select(DiagnosticEvidence)))
    assert rows and all(row.rule_id and row.question_id for row in rows)
    rule = db.get(DiagnosticRule, rows[0].rule_id)
    assert rule.active and rule.kind == "question" and rule.definition["options"]


def test_changing_an_answer_changes_the_result(api):
    session = api.diagnosed()
    revised = api.answer(session["id"], "other_charger", "same")
    revised = api.run(revised, CHARGER_ANSWERS)
    assert fault(revised, "charger_fault")["status"] != "supported"
    back = api.run(api.answer(session["id"], "other_charger", "works"), CHARGER_ANSWERS)
    assert fault(back, "charger_fault")["status"] == "supported"


def test_known_facts_are_used_and_not_asked_again(api):
    device = api.device(specifications={"ram_gb": 4, "storage_type": "Hard disk"})
    session = api.start(device["id"], "My laptop is very slow. I hear clicking sounds and it has disk errors.")
    sources = {item["key"]: item["source"] for item in session["answered"]}
    assert sources == {
        "select_problem": "description",
        "memory_amount": "device",
        "drive_type": "device",
        "drive_warning": "description",
    }
    quoted = next(item for item in session["answered"] if item["key"] == "drive_warning")
    assert "clicking sounds" in quoted["quote"]
    session = api.run(session, {})
    assert len({item["key"] for item in session["answered"]}) == len(session["answered"])


def test_an_unclear_description_leads_to_a_choice(api):
    session = api.start(api.device()["id"], "It behaves in a strange way since Monday")
    assert session["questions_left_at_most"] is None  # Every problem has its own questions.
    session = api.answer(session["id"], "safety_screen", "none")
    question = session["current_question"]
    assert question["key"] == "select_problem" and session["questions_left_at_most"] is None
    assert "did not recognise" in question["reason"]
    assert len(question["options"]) == 37  # every problem, and "not listed"
    session = api.answer(session["id"], "select_problem", "flickering")
    assert session["problem"]["key"] == "flickering"
    assert session["current_question"]["key"] in {"recent_event", "lid_angle"}
    assert session["questions_left_at_most"] >= 1


def test_a_wrong_guess_can_be_corrected(api):
    session = api.start(api.device()["id"], "The battery does not charge past 80%. The screen is what worries me.")
    first = session["answered"][0]
    assert (first["key"], first["source"]) == ("select_problem", "description")
    assert first["answer"] == session["problem"]["title"] and first["quote"] in session["problem"]["description"]
    guessed = session["problem"]["key"]
    session = api.run(session, {})
    assert session["status"] == "completed"
    session = api.answer(session["id"], "select_problem", "flickering")
    assert session["status"] == "in_progress" and session["problem"]["key"] == "flickering" != guessed
    assert session["answered"][0]["source"] == "user"
    # The danger signs were already ruled out, so only questions on the new problem follow.
    assert session["current_question"]["key"] not in {"safety_screen", "select_problem"}
    assert "Screen flickers" in session["problem"]["title"]


def test_two_problems_in_one_description_come_first_in_the_choice(api):
    session = api.start(api.device()["id"], "The screen flickers and the wifi drops")
    question = api.answer(session["id"], "safety_screen", "none")["current_question"]
    assert "more than one problem" in question["reason"]
    outside = [option["value"] for option in question["options"] if option["group"] is None]
    assert outside == ["wifi_drops", "flickering", "not_listed"]
    assert [question["options"][index]["value"] for index in (0, 1, -1)] == outside


def test_a_problem_without_rules_is_not_guessed(api):
    session = api.start(api.device()["id"], "The sticker is fading")
    session = api.answer(session["id"], "safety_screen", "none")
    session = api.answer(session["id"], "select_problem", "not_listed")
    assert session["status"] == "completed" and session["faults"] == []
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert "has no rules for this problem" in results["summary"]
    assert "The cause is unknown, because FixIt has no rules for this problem." in results["uncertainties"]
    assert [step["who"] for step in results["steps"]] == ["technician"]


def test_an_early_finish_says_what_nobody_checked(api):
    session = api.start(api.device()["id"])
    for key, value in {"safety_screen": "none", "recent_event": "nothing", "runs_plugged_in": "yes"}.items():
        assert session["current_question"]["key"] == key
        session = api.post(f"/diagnosis/{session['id']}/answer", {"question_key": key, "values": [value]})
    session = api.post(f"/diagnosis/{session['id']}/finish")
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert "The evidence supports: worn or failed battery." in results["summary"]
    assert "Less likely or ruled out: 4 other causes." in results["summary"]
    notes = results["uncertainties"]
    assert "Whether the wall socket works." in notes and len(set(notes)) == len(notes)
    assert "What happened just before the problem began." not in notes
    assert "Main board or power circuit fault: only an inspection inside the device can confirm it." in notes


def test_finishing_early_needs_the_safety_check(api):
    session = api.start(api.device()["id"])
    api.post(f"/diagnosis/{session['id']}/finish", expect=409)
    session = api.answer(session["id"], "safety_screen", "none")
    finished = api.post(f"/diagnosis/{session['id']}/finish")
    assert finished["status"] == "completed"
    assert {item["status"] for item in finished["faults"]} == {"unknown"}


def test_invalid_answers_are_rejected(api):
    session = api.start(api.device()["id"])
    api.answer(session["id"], "safety_screen", "fine", expect=422)
    api.answer(session["id"], "safety_screen", "smoke", "none", expect=422)
    api.answer(session["id"], "charger_light", "lit", expect=409)
    api.post(f"/diagnosis/{session['id']}/answer", {"question_key": "safety_screen", "values": []}, expect=422)
    api.post("/diagnosis/start", {"device_id": session["device"]["id"], "description": "hm"}, expect=422)


def test_photos_must_belong_to_the_same_device(api):
    from tests.support import photo

    other = api.upload(api.device()["id"], photo())[0]
    body = {"device_id": api.device()["id"], "description": "It is slow", "image_ids": [other["id"]]}
    api.post("/diagnosis/start", body, expect=422)


def test_sessions_are_listed_newest_first_and_by_device(api):
    first, second = api.device()["id"], api.device()["id"]
    one, two = api.start(first), api.start(second, "The screen flickers")
    assert [item["id"] for item in api.get("/diagnosis")] == [two["id"], one["id"]]
    assert [item["id"] for item in api.get(f"/diagnosis?device_id={first}")] == [one["id"]]


def test_the_model_reads_the_text_but_the_rules_decide(api, model):
    model.output = {
        "problem_key": "not_charging",
        "other_problem_keys": ["made_up_problem"],
        "symptoms": [
            {"label": "No charge", "quote": "will not take a charge"},
            {"label": "Broken board", "quote": "the board is broken"},
        ],
        "answers": [
            {"question_key": "charger_light", "option": "dark", "quote": "the little lamp stays off"},
            {"question_key": "outlet_check", "option": "works", "quote": "words the user never wrote"},
            {"question_key": "invented", "option": "yes", "quote": "the little lamp stays off"},
        ],
    }
    text = "It will not take a charge and the little lamp stays off."
    session = api.start(api.device()["id"], text)
    assert session["problem"]["extraction_method"] == "llm"
    assert [item["label"] for item in session["problem"]["symptoms"]] == ["No charge"]
    assert [item["key"] for item in session["answered"]] == ["select_problem", "charger_light"]

    model.reply = "Your answers support a faulty charger, because the laptop works with another one."
    session = api.run(session, CHARGER_ANSWERS)
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert (results["summary"], results["summary_method"]) == (model.reply, "llm")
    assert fault(session, "charger_fault")["status"] == "supported"


def test_without_a_working_model_the_rules_take_over(api, model):
    session = api.start(api.device()["id"])
    assert session["problem"]["extraction_method"] == "rules"
    assert "unavailable" in session["problem"]["extraction_note"]
    reply = api.post(f"/diagnosis/{session['id']}/explain", {"message": "What do you mean?"})
    assert reply["method"] == "rules" and reply["text"]
