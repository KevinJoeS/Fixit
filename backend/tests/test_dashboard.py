from datetime import date

TODAY = str(date.today())


def _assess(api, device_id: str, repair: int = 1500) -> dict:
    session = api.diagnosed(device_id)
    body = {
        "session_id": session["id"],
        "repair_cost": {"amount": repair, "source": "technician_quote"},
        "replacement_cost": {"amount": 45000, "source": "seen_price"},
        "reliability": "serious" if repair > 20000 else "none",
    }
    return api.post("/repair-assessment", body, expect=201)["result"]


def _event(api, device_id: str, event: str, **extra) -> None:
    api.post(f"/devices/{device_id}/usage", {"event": event, "occurred_on": TODAY, **extra}, expect=201)


def test_a_new_account_shows_zeros_and_nothing_invented(api):
    summary = api.get("/dashboard/summary")
    assert {summary[key] for key in ("devices", "devices_assessed", "sessions_total", "open_alerts")} == {0}
    assert summary["recent_sessions"] == summary["recent_reports"] == []
    impact = api.get("/dashboard/impact")
    assert impact["waste_avoided_kg"] == impact["potential_waste_kg"] == impact["additional_years"] == 0
    assert set(impact["outcomes"].values()) == {0}


def test_the_summary_counts_stored_rows(api):
    device = api.device()["id"]
    api.start(device)
    session = api.diagnosed(device)
    report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
    summary = api.get("/dashboard/summary")
    assert (summary["devices"], summary["devices_assessed"]) == (1, 1)
    assert (summary["sessions_total"], summary["sessions_in_progress"]) == (2, 1)
    assert summary["recent_sessions"][0]["id"] == session["id"]
    assert summary["recent_reports"][0]["id"] == report["id"]


def test_a_recommendation_is_never_counted_as_avoided_waste(api):
    device = api.device(weight_kg=1.5)["id"]
    assert _assess(api, device)["potential_waste_avoided_kg"] == 1.5
    impact = api.get("/dashboard/impact")
    assert (impact["waste_avoided_kg"], impact["potential_waste_kg"]) == (0, 1.5)

    _event(api, device, "repaired")
    impact = api.get("/dashboard/impact")
    assert (impact["devices_repaired"], impact["devices_kept_in_use"]) == (1, 0)
    assert (impact["waste_avoided_kg"], impact["potential_waste_kg"]) == (0, 1.5)

    _event(api, device, "in_use", expected_additional_years=2)
    impact = api.get("/dashboard/impact")
    assert (impact["devices_repaired"], impact["devices_kept_in_use"]) == (1, 1)
    assert (impact["waste_avoided_kg"], impact["potential_waste_kg"]) == (1.5, 0)
    assert impact["additional_years"] == 2

    _event(api, device, "recycled")
    impact = api.get("/dashboard/impact")
    assert (impact["waste_avoided_kg"], impact["devices_replaced"]) == (0, 1)


def test_impact_adds_up_over_several_devices(api):
    kept, waiting, replaced, untouched = (api.device(weight_kg=weight)["id"] for weight in (1.2, 2.5, 3, 4))
    _assess(api, kept)
    _event(api, kept, "repaired")
    _event(api, kept, "in_use")
    _assess(api, waiting)
    assert _assess(api, replaced, repair=35000)["outcome"] == "replacement_may_be_more_economical"
    _event(api, replaced, "replaced")
    impact = api.get("/dashboard/impact")
    assert impact["devices_assessed"] == 3
    assert (impact["waste_avoided_kg"], impact["potential_waste_kg"]) == (1.2, 2.5)
    assert impact["outcomes"] == {
        "repair_recommended": 2,
        "professional_inspection_required": 0,
        "replacement_may_be_more_economical": 1,
    }
    assert {row["device_id"]: row["state"] for row in impact["devices"]} == {
        kept: "kept_in_use",
        waiting: "assessed",
        replaced: "replaced",
        untouched: "not_assessed",
    }


def test_only_the_newest_recommendation_counts(api):
    device = api.device()["id"]
    _assess(api, device)
    _assess(api, device, repair=35000)
    impact = api.get("/dashboard/impact")
    assert sum(impact["outcomes"].values()) == 1
    assert impact["potential_waste_kg"] == 0


def test_an_open_alert_asks_for_an_inspection_whatever_was_recommended_before(api):
    device = api.device()["id"]
    _assess(api, device)
    stopped = api.start(device, "The battery is swollen")
    impact = api.get("/dashboard/impact")
    assert impact["outcomes"]["professional_inspection_required"] == 1
    assert impact["outcomes"]["repair_recommended"] == impact["potential_waste_kg"] == 0
    api.post(f"/safety-alerts/{stopped['alerts'][0]['id']}/resolve", {"reason": "inspected"})
    assert api.get("/dashboard/impact")["outcomes"]["repair_recommended"] == 1


def test_an_assumed_weight_is_labelled(api):
    api.device()
    api.device(weight_kg=1.4)
    rows = api.get("/dashboard/impact")["devices"]
    assert sorted((row["weight_kg"], row["weight_is_assumption"]) for row in rows) == [(1.4, False), (2.0, True)]
