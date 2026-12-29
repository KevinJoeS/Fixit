"""The written scenarios, through the pure engines and through the API."""

import pytest
from simulate import DATASETS, failures, load_scenarios, run

from app.diagnostic_rules.loader import load_yaml
from app.services.troubleshooting.extraction import extract_with_rules

SCENARIOS = load_scenarios("laptop")
PHRASINGS = load_yaml(DATASETS / "phrasings" / "laptop.yaml")["phrasings"]
IDS = [item["id"] for item in SCENARIOS]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=IDS)
def test_engines(scenario, laptop, safety):
    assert failures(scenario, run(laptop, safety, scenario)) == []


@pytest.mark.parametrize("scenario", SCENARIOS, ids=IDS)
def test_api(scenario, api):
    expect = scenario["expect"]
    device = api.device(specifications=scenario.get("specifications", {}))
    session = api.start(device["id"], scenario["description"])
    answers = {"select_problem": expect.get("problem", [""])[0], **scenario["answers"]}
    session = api.run(session, answers, screen=tuple(scenario.get("screen", ["none"])))
    results = api.get(f"/diagnosis/{session['id']}/results")

    if "safety" in expect:
        assert session["status"] == "safety_stopped"
        assert set(expect["safety"]) <= {alert["condition_key"] for alert in session["alerts"]}
        assert all(step["fault"] is None for step in results["steps"])
        return
    assert session["status"] == "completed"
    assert session["problem"]["key"] in expect["problem"]
    leading = session["faults"][0]
    assert leading["key"] in expect["leading"] and leading["status"] in expect["status"]
    # Every result says why, what is uncertain and what to do next.
    assert leading["evidence"] and leading["next_steps"]
    assert all(item["statement"] for item in leading["evidence"])
    assert results["summary"] and results["uncertainties"] and results["technician_questions"]


def test_the_scenarios_cover_the_specified_cases():
    assert len([item for item in SCENARIOS if item["id"] <= "S12"]) == 12


@pytest.mark.parametrize(("expected", "text"), [(key, text) for key, texts in PHRASINGS.items() for text in texts])
def test_everyday_wording_is_recognised(expected, text, laptop):
    found = extract_with_rules(laptop, text)
    assert expected in {found.problem_key, *found.candidates}
    assert found.problem_key in {expected, None}


def test_every_problem_has_example_wording(laptop):
    assert set(PHRASINGS) == set(laptop.problems)
