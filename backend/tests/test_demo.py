"""The sample data must keep working, because it is how people first see FixIt."""

import pytest

from app import demo


def test_the_demo_shows_every_kind_of_result(api):
    def call(method, path, body=None):
        response = api.client.request(method, f"/api{path}", json=body)
        assert response.is_success, f"{method} {path}: {response.text}"
        return response.json()

    assert len(demo.fill(call)) == len(demo.CASES)
    with pytest.raises(demo.DemoError, match="already has devices"):
        demo.fill(call)

    # Sample data must be recognisable as such.
    assert all("made up" in api.get(f"/devices/{item['id']}")["usage_notes"] for item in api.get("/devices"))

    assert sorted(session["status"] for session in api.get("/diagnosis")) == [
        "completed",
        "completed",
        "completed",
        "in_progress",
        "safety_stopped",
    ]
    outcomes = [report["outcome"] for report in api.get("/reports")]
    assert outcomes.count("repair_recommended") == 2
    assert outcomes.count("replacement_may_be_more_economical") == 1
    assert outcomes.count("professional_inspection_required") == 1
    impact = api.get("/dashboard/impact")
    assert impact["devices_assessed"] == 4 and impact["devices_kept_in_use"] == 1


def test_the_demo_uses_answers_that_exist(laptop):
    for case in demo.CASES:
        for key, value in case.get("answers", {}).items():
            assert value in laptop.questions[key].options, (case["title"], key, value)
