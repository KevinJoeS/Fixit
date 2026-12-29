"""Turning a description into a known problem, without a language model."""

import pytest

from app.services.troubleshooting.extraction import answers_from_device, extract_with_model, extract_with_rules
from tests.support import FakeModel


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("My laptop won't charge anymore", "not_charging"),
        ("the battery dies within an hour", "battery_drain"),
        ("Nothing happens when I press the power button", "no_power"),
        ("The Wi-Fi keeps dropping every few minutes", "wifi_drops"),
        ("screen flickers when I move the lid", "flickering"),
    ],
)
def test_common_wordings_find_their_problem(laptop, text, problem):
    result = extract_with_rules(laptop, text)
    assert result.problem_key == problem
    assert result.symptoms[0]["quote"] in text


@pytest.mark.parametrize(
    ("text", "question", "answer"),
    [
        ("The charger light stays off", "charger_light", "dark"),
        ("the light on the charger doesn't come on", "charger_light", "dark"),
        ("The charging light is on", "charger_light", "lit"),
        ("the power light keeps blinking", "charger_light", "flickers"),
        ("Nothing happens when I press the power button", "power_response", "nothing"),
        ("the fan spins but the screen stays black", "power_response", "lights_no_picture"),
        ("It turns on and then shuts off again", "power_response", "starts_then_stops"),
        ("It shuts down when I play games", "shutdown_when", "heavy_use"),
        ("It dies at 40% battery", "battery_jump", "yes"),
        ("the fan is very loud", "fan_behaviour", "loud"),
        ("The fan doesn't spin any more", "fan_behaviour", "silent_hot"),
        ("Task manager shows the disk at 100%", "load_check", "disk"),
        ("Sound works fine with headphones", "headphones", "yes"),
        ("There is no sound through headphones", "headphones", "no"),
        ("A USB keyboard works", "external_keyboard", "works"),
        ("Wi-Fi is fine next to the router", "near_router", "yes"),
        ("It says no boot device", "error_message", "no_drive"),
        ("I get a blue screen", "error_message", "code"),
        ("It is stable in safe mode", "safe_mode", "stable"),
        ("The lid won't stay up", "hinge_feel", "loose"),
        ("I dropped it last week", "recent_event", "drop"),
        ("my laptop fell off the desk", "recent_event", "drop"),
        ("I tried another charger and it still doesn't charge", "other_charger", "same"),
    ],
)
def test_clear_statements_answer_a_question(laptop, text, question, answer):
    found = extract_with_rules(laptop, text).answers
    assert (found[question].value, found[question].quote) == (answer, text)


@pytest.mark.parametrize(
    ("text", "question"),
    [
        ("The Wi-Fi dropped again", "recent_event"),
        ("The battery fell from 80% to 20%", "recent_event"),
        ("The frame rate dropped after a while", "recent_event"),
        ("The keyboard light is off", "charger_light"),
        ("The charger light is on, then it goes out", "charger_light"),
        # Two answers fit, so FixIt asks.
        ("The charging light stays off. Sometimes the charging light flickers.", "charger_light"),
        ("The fan is not loud", "fan_behaviour"),
        # Whether it is too hot to hold is a safety matter, so "hot" alone never answers it.
        ("It gets very hot", "heat_level"),
        ("Headphones do not work either", "headphones"),
        ("A USB keyboard does not work", "external_keyboard"),
        ("It is slow even next to the router", "near_router"),
        ("I play games on the sofa", "shutdown_when"),
    ],
)
def test_other_wordings_do_not_answer_it(laptop, text, question):
    found = extract_with_rules(laptop, text).answers
    # Some of these do say something, but never the opposite of what they mean.
    allowed = {"headphones": "no", "external_keyboard": "same", "near_router": "no"}
    assert question not in found or found[question].value == allowed.get(question)


def test_unclear_text_is_left_open(laptop):
    result = extract_with_rules(laptop, "It has been odd since Tuesday")
    assert result.problem_key is None and result.symptoms == [] and result.answers == {}


def test_two_equally_likely_problems_are_offered_and_not_chosen(laptop):
    result = extract_with_rules(laptop, "It is very slow. It does not charge.")
    assert {"slow_performance", "not_charging"} <= set(result.candidates)
    assert len(result.symptoms) >= 2


def test_device_facts_answer_questions_only_when_they_match(laptop):
    assert answers_from_device(laptop, {"ram_gb": "4"})["memory_amount"].source == "device"
    assert answers_from_device(laptop, {"processor": "Intel Core i5"}) == {}


def test_a_model_cannot_add_keys_or_quotes_of_its_own(laptop):
    output = {
        "problem_key": "exploding_screen",
        "other_problem_keys": ["not_charging", "nonsense"],
        "symptoms": [{"label": "No charge", "quote": "never said"}],
        "answers": [{"question_key": "charger_light", "option": "purple", "quote": "not charging"}],
    }
    result = extract_with_model(laptop, "It is not charging", FakeModel(output=output))
    assert result.problem_key is None and result.candidates == ["not_charging"]
    assert result.symptoms == [] and result.answers == {}


def test_a_model_cannot_slip_a_diagnosis_into_a_symptom(api, model):
    text = "It will not take a charge and it smells of nothing."
    model.output = {
        "problem_key": "not_charging",
        "other_problem_keys": [],
        "symptoms": [
            {"label": "Does not charge", "quote": "will not take a charge"},
            {"label": "Dead motherboard", "quote": "will not take a charge"},
            {"label": "Open the case to check", "quote": "will not take a charge"},
        ],
        "answers": [],
    }
    session = api.start(api.device()["id"], text)
    assert [item["label"] for item in session["problem"]["symptoms"]] == ["Does not charge"]
