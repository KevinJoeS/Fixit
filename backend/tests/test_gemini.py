"""Gemini as an optional helper: what it is sent, what it may change, and what happens when it fails."""

import json
import logging

import pytest
from pydantic import ValidationError

from app.ai import gemini
from app.ai.gemini import GeminiModel, without_personal_details
from app.ai.llm import LLMError, get_language_model
from app.core.config import Settings
from app.services.troubleshooting.extraction import SuggestionOutput

KEY = "test-key-not-real"
UNCLEAR = "It acts strange since Tuesday, please help."


def answer(text: str, status: str = "completed") -> bytes:
    steps = [
        {"type": "thought", "signature": "abc"},
        {"type": "model_output", "content": [{"type": "text", "text": text}]},
    ]
    return json.dumps({"status": status, "steps": steps}).encode()


@pytest.fixture
def google(monkeypatch):
    """Stands in for Google's server and records what it is sent."""

    class Google:
        reply = (200, answer('{"problem_keys": ["wifi_drops"]}'))
        requests: list = []
        fails: Exception | None = None

    class Connection:
        def __init__(self, host, timeout):
            assert host == "generativelanguage.googleapis.com" and timeout <= 15

        def request(self, method, path, body, headers):
            if Google.fails:
                raise Google.fails
            Google.requests.append((path, json.loads(body), headers))

        def getresponse(self):
            response = type("Response", (), {})()
            response.status, response.read = Google.reply[0], lambda: Google.reply[1]
            return response

        def close(self):
            pass

    Google.requests = []
    monkeypatch.setattr(gemini, "HTTPSConnection", Connection)
    return Google


def ask(content: str = "Wi-Fi drops") -> SuggestionOutput:
    return GeminiModel(KEY, "gemini-test").structured(system="Match it.", content=content, schema=SuggestionOutput)


# The client


def test_the_request_holds_text_only_and_the_key_stays_in_the_header(google):
    assert ask().problem_keys == ["wifi_drops"]
    [(path, body, headers)] = google.requests
    assert headers["x-goog-api-key"] == KEY
    assert KEY not in path and KEY not in json.dumps(body)
    assert body["store"] is False and body["input"] == "Wi-Fi drops"
    assert body["response_format"]["schema"]["required"] == ["problem_keys"]


def test_personal_details_are_removed_before_sending(google):
    ask("Write to asha@example.com or +91 98765 43210. It shows error 0x0000007B after 30 minutes.")
    sent = google.requests[0][1]["input"]
    assert "asha" not in sent and "98765" not in sent
    assert "0x0000007B" in sent and "30 minutes" in sent


def test_ordinary_text_is_not_changed():
    text = "8 GB RAM, bought in 2021, 80% battery, error 0xc000021a"
    assert without_personal_details(text) == text


@pytest.mark.parametrize(
    "reply",
    [
        (400, b'{"error": {"message": "API key not valid"}}'),
        (429, b"{}"),
        (503, b"<html>"),
        (200, b"not json"),
        (200, b"[]"),
        (200, b'{"status": "completed"}'),
        (200, answer("", "completed")),
        (200, answer('{"problem_keys": ["wifi_drops"]}', "incomplete")),
        (200, answer('{"other": 1}')),
        (200, answer("I think it is the Wi-Fi.")),
    ],
)
def test_every_bad_answer_becomes_one_kind_of_error(google, reply):
    google.reply = reply
    with pytest.raises(LLMError) as error:
        ask()
    assert KEY not in str(error.value)


@pytest.mark.parametrize("failure", [TimeoutError("slow"), OSError("offline"), ValueError(f"bad header {KEY}")])
def test_a_lost_connection_does_not_leak_the_key(google, failure):
    google.fails = failure
    with pytest.raises(LLMError) as error:
        ask()
    assert KEY not in str(error.value) and error.value.__cause__ is None


# The settings


def test_without_a_key_there_is_no_model():
    assert get_language_model() is None


def test_a_key_turns_it_on_and_is_never_shown(client, monkeypatch):
    settings = Settings(gemini_api_key=KEY)
    monkeypatch.setattr("app.ai.llm.get_settings", lambda: settings)
    assert KEY not in repr(settings)
    response = client.get("/api/capabilities")
    assert response.json()["language_model"] == {
        "available": True,
        "provider": "Google Gemini",
        "model": "gemini-3.5-flash-lite",
        "online": True,
    }
    assert KEY not in response.text


def test_a_model_name_cannot_carry_anything_else():
    with pytest.raises(ValidationError):
        Settings(gemini_model="../other?key=1")


# In a check


def test_nothing_is_sent_without_consent(api, online_model):
    online_model.output = {"problem_keys": ["wifi_drops"]}
    session = api.start(api.device()["id"], UNCLEAR)
    assert online_model.calls == [] and session["problem"]["extraction_method"] == "rules"


def test_a_danger_stops_the_check_before_anything_is_sent(api, online_model):
    online_model.output = {"problem_keys": ["battery_drain"]}
    session = api.start(api.device()["id"], "The battery is swollen", allow_online=True)
    assert session["status"] == "safety_stopped" and online_model.calls == []


def test_the_user_confirms_a_suggestion_after_the_safety_question(api, online_model):
    online_model.output = {"problem_keys": ["wifi_drops", "made_up", "bluetooth_fault"]}
    session = api.start(api.device()["id"], UNCLEAR, allow_online=True)
    assert session["problem"]["key"] is None and session["problem"]["extraction_method"] == "llm"
    assert session["current_question"]["key"] == "safety_screen"
    session = api.post(f"/diagnosis/{session['id']}/answer", {"question_key": "safety_screen", "values": ["none"]})
    question = session["current_question"]
    assert question["key"] == "select_problem"
    assert [option["value"] for option in question["options"][:2]] == ["wifi_drops", "bluetooth_fault"]
    assert "made_up" not in {option["value"] for option in question["options"]}


def test_no_extra_question_if_the_rules_found_the_same_problem(api, online_model):
    online_model.output = {"problem_keys": ["not_charging"]}
    session = api.start(api.device()["id"], "It is not charging", allow_online=True)
    assert session["problem"]["key"] == "not_charging"


def test_a_different_suggestion_does_not_overrule_the_rules(api, online_model):
    online_model.output = {"problem_keys": ["no_sound"]}
    session = api.start(api.device()["id"], "It is not charging", allow_online=True)
    assert session["problem"]["key"] is None  # The user decides between the two.


@pytest.mark.parametrize("output", [None, {"problem_keys": []}, {"problem_keys": ["made_up"]}])
def test_without_a_useful_answer_the_rules_go_on(api, online_model, output):
    online_model.output = output
    session = api.start(api.device()["id"], "It is not charging", allow_online=True)
    assert session["problem"]["key"] == "not_charging"
    assert session["problem"]["extraction_method"] == "rules" and session["problem"]["extraction_note"]


def test_it_reads_the_description_and_nothing_else(api, online_model):
    """Answers, results and questions stay on this computer, even with consent."""
    online_model.output, online_model.reply = {"problem_keys": ["not_charging"]}, "A summary from the internet."
    session = api.start(api.device()["id"], "It is not charging", allow_online=True)
    assert session["assistant_available"] is False
    reply = api.post(f"/diagnosis/{session['id']}/explain", {"message": "What do you mean?"})
    api.post(f"/diagnosis/{session['id']}/answer", {"question_key": "safety_screen", "values": ["none"]})
    api.post(f"/diagnosis/{session['id']}/finish")
    results = api.get(f"/diagnosis/{session['id']}/results")
    assert reply["method"] == results["summary_method"] == "rules"
    assert len(online_model.calls) == 1


def test_a_failure_is_logged_without_the_description(api, online_model, caplog):
    with caplog.at_level(logging.DEBUG):
        api.start(api.device()["id"], UNCLEAR, allow_online=True)
    assert "strange since Tuesday" not in caplog.text
