"""The safety engine on its own, then its power over the rest of the app."""

import ast
import inspect

import pytest
from simulate import DATASETS

from app.diagnostic_rules.loader import get_categories, load_yaml
from app.services.safety import engine as safety_module
from app.services.safety.rule_check import check_rule_text
from tests.support import CHARGER_ANSWERS, FakeModel

DATA = load_yaml(DATASETS / "safety" / "statements.yaml")
HAZARDS = [(key, text) for key, texts in DATA["hazards"].items() for text in texts]
CONDITIONS = [
    "swollen_battery", "burning_smell", "smoke", "sparks",
    "liquid_damage", "melted_cable", "exposed_electrical", "excessive_heat",
]  # fmt: skip


@pytest.mark.parametrize(("condition", "text"), HAZARDS)
def test_described_hazards_are_detected(safety, condition, text):
    assert condition in {hit.condition.key for hit in safety.check_text(text)}


@pytest.mark.parametrize("text", DATA["harmless"])
def test_harmless_descriptions_raise_nothing(safety, text):
    assert safety.check_text(text) == []


@pytest.mark.parametrize("text", DATA["unsafe_instructions"])
def test_unsafe_instructions_are_blocked(safety, text):
    assert safety.screen_text(text, [])
    assert safety.guard_steps([text, "Restart the laptop."], []).steps == ["Restart the laptop."]


@pytest.mark.parametrize("text", DATA["safe_text"])
def test_ordinary_explanations_are_allowed_until_an_alert_is_open(safety, text):
    assert safety.screen_text(text, []) is None
    assert safety.screen_text(text, ["smoke"])


def test_every_critical_condition_from_the_specification_exists(safety):
    assert [condition.key for condition in safety.rules.conditions] == CONDITIONS
    assert [option.value for option in safety.screen_question.options.values()] == [*CONDITIONS, "none"]
    assert "unsure" not in {option["value"] for option in safety.screen_question.choices()}


def test_an_open_condition_replaces_every_step(safety):
    guarded = safety.guard_steps(["Try another charger.", "Update the driver."], ["swollen_battery"])
    assert not guarded.allowed
    assert guarded.steps == safety.conditions["swollen_battery"].actions
    assert guarded.removed == ["Try another charger.", "Update the driver."]


def test_vague_wording_points_the_safety_question_at_the_danger(safety):
    assert safety.check_text("some soda got under the keycaps") == []
    reason = safety.screen_reason("some soda got under the keycaps")
    assert "soda" in reason and safety.conditions["liquid_damage"].screen_label in reason
    assert "Safety comes first" in safety.screen_reason("It forgets my password")


def test_rule_files_with_an_unsafe_instruction_are_refused(safety, laptop):
    check_rule_text(get_categories(), safety)
    fault = laptop.faults["charger_fault"].model_copy(update={"repair": "Open the charger and replace the fuse."})
    unsafe = laptop.model_copy(update={"faults": {**laptop.faults, "charger_fault": fault}})
    with pytest.raises(ValueError, match="Open the charger"):
        check_rule_text({"laptop": unsafe}, safety)


def test_the_safety_engine_does_not_depend_on_the_model_or_the_diagnosis():
    tree = ast.parse(inspect.getsource(safety_module))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert {name for name in imported if name.startswith("app.")} == {"app.diagnostic_rules.loader", "app.utils.text"}


# Through the API


@pytest.mark.parametrize("condition", CONDITIONS)
def test_every_condition_stops_a_session_from_the_safety_question(api, safety, condition):
    session = api.start(api.device()["id"])
    assert session["current_question"]["key"] == "safety_screen"
    session = api.answer(session["id"], "safety_screen", condition)
    assert session["status"] == "safety_stopped"
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert [step["text"] for step in results["steps"]] == safety.conditions[condition].actions
    assert results["session"]["faults"] == []
    api.answer(session["id"], "safety_screen", "none", expect=409)
    api.answer(session["id"], "charger_light", "lit", expect=409)


def test_a_hazard_in_the_description_stops_before_any_question_or_model_call(api, model):
    session = api.start(api.device()["id"], "It smells of burning plastic when I charge it")
    assert session["status"] == "safety_stopped"
    assert not any(item["source"] == "user" for item in session["answered"]) and session["current_question"] is None
    assert session["alerts"][0]["source"] == "description"
    assert model.calls == []


def test_a_hazard_in_a_message_to_the_assistant_stops_the_session(api, model):
    session = api.start(api.device()["id"])
    model.calls.clear()
    model.reply = "That is normal. Carry on charging it."
    reply = api.post(f"/diagnosis/{session['id']}/explain", {"message": "There is smoke now, is that normal?"})
    assert reply["safety_stopped"] and reply["method"] == "rules"
    assert "Carry on" not in reply["text"]
    assert model.calls == []
    assert api.get(f"/diagnosis/{session['id']}")["status"] == "safety_stopped"


@pytest.mark.parametrize("text", [*DATA["unsafe_instructions"][:8], "There is a 90% chance that it is the charger."])
def test_unsafe_model_text_never_reaches_the_user(api, model, text):
    session = api.start(api.device()["id"])
    model.reply = text
    reply = api.post(f"/diagnosis/{session['id']}/explain", {"message": "What does this mean?"})
    assert reply["method"] == "rules" and text not in reply["text"]
    session = api.run(session, CHARGER_ANSWERS)
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert results["summary_method"] == "rules" and text not in str(results)


def test_an_open_critical_alert_blocks_a_new_session_until_it_is_resolved(api):
    device = api.device()["id"]
    stopped = api.start(device, "The battery is swollen")
    assert api.get("/dashboard/summary")["open_alerts"] == 1
    refused = api.post("/diagnosis/start", {"device_id": device, "description": "It is slow"}, expect=409)
    assert refused["code"] == "open_safety_alert"
    alert = stopped["alerts"][0]["id"]
    resolved = api.post(f"/safety-alerts/{alert}/resolve", {"reason": "inspected", "note": "Checked by a shop"})
    assert resolved["resolved_at"] and "Checked by a shop" in resolved["resolution"]
    assert api.start(device, "It is slow")["status"] == "in_progress"
    # The old session keeps its result.
    assert api.get(f"/diagnosis/{stopped['id']}")["status"] == "safety_stopped"


def test_a_stopped_check_leaves_no_diagnosis_behind(api):
    """Causes gathered before the stop could contradict the warning: "worn battery: less likely"."""
    session = api.start(api.device()["id"], "It won't charge since Friday. The charger light stays off.")
    assert session["faults"]
    session = api.answer(session["id"], "safety_screen", "swollen_battery")
    assert session["status"] == "safety_stopped" and session["faults"] == []
    quote = {"session_id": session["id"], "repair_cost": {"amount": 50, "source": "technician_quote"}}
    result = api.post("/repair-assessment/preview", quote)
    assert result["outcome"] == "professional_inspection_required" and result["repair_options"] == []


def test_an_open_alert_overrides_the_other_checks_of_the_device(api, safety):
    device = api.device()["id"]
    finished, running = api.diagnosed(device), api.start(device)
    api.start(device, "The battery is swollen")
    for session in (finished, running):
        alerts = api.get(f"/diagnosis/{session['id']}")["alerts"]
        assert [alert["condition_key"] for alert in alerts] == ["swollen_battery"]
    steps = api.get(f"/diagnosis/{finished['id']}/results")["steps"]
    assert [step["text"] for step in steps] == safety.conditions["swollen_battery"].actions
    assert api.answer(running["id"], "safety_screen", "none")["status"] == "safety_stopped"


def test_a_closed_alert_sends_a_stopped_check_to_a_new_one(api):
    stopped = api.start(api.device()["id"], "The battery is swollen")
    api.post(f"/safety-alerts/{stopped['alerts'][0]['id']}/resolve", {"reason": "mistake"})
    steps = api.get(f"/diagnosis/{stopped['id']}/results")["steps"]
    assert len(steps) == 1 and "Start a new check" in steps[0]["text"]


def test_a_model_cannot_answer_the_safety_question(api, model: FakeModel):
    model.output = {
        "problem_key": "not_charging",
        "other_problem_keys": [],
        "symptoms": [],
        "answers": [{"question_key": "safety_screen", "option": "none", "quote": "not charging"}],
    }
    session = api.start(api.device()["id"])
    assert session["problem"]["extraction_method"] == "llm"
    assert session["current_question"]["key"] == "safety_screen"
    assert "safety_screen" not in {item["key"] for item in session["answered"]}
