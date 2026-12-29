from datetime import date, timedelta

import pytest

from app.utils.dates import latest_today
from tests.support import DEVICE


def test_categories_come_from_the_rule_files(api):
    laptop = api.get("/device-categories")[0]
    assert laptop["slug"] == "laptop"
    assert {"front", "back", "screen", "keyboard", "charging_port", "hinges", "other"} == {
        view["key"] for view in laptop["image_views"]
    }
    assert len(laptop["problem_groups"]) == 10


def test_register_read_update_and_delete(api):
    device = api.device()
    assert device["name"] == "Lenovo ThinkPad E14"
    assert device["age_years"] == date.today().year - 2023
    assert [row["key"] for row in device["specifications"]] == ["operating_system", "processor", "ram_gb"]

    changed = {**DEVICE, "condition": "worn", "specifications": {"ram_gb": 32, "storage_type": "SSD"}}
    updated = api.call("PUT", f"/devices/{device['id']}", json=changed)
    assert updated["condition"] == "worn"
    assert {row["key"]: row["value"] for row in updated["specifications"]} == {"ram_gb": "32", "storage_type": "SSD"}
    assert api.get(f"/devices/{device['id']}") == updated

    api.device(model="IdeaPad 3")
    assert [item["model"] for item in api.get("/devices")] == ["IdeaPad 3", "ThinkPad E14"]
    api.call("DELETE", f"/devices/{device['id']}", 204)
    api.get(f"/devices/{device['id']}", expect=404)


def test_an_approximate_age_is_enough(api):
    device = api.device(purchase_year=None, approximate_age_years=2.5)
    assert device["age_years"] == 2.5


@pytest.mark.parametrize(
    "changes",
    [
        {"category": "toaster"},
        {"purchase_year": date.today().year + 1},
        {"purchase_year": None},
        {"condition": "perfect"},
        {"usage_profile": "mining"},
        {"specifications": {"colour": "red"}},
        {"specifications": {"ram_gb": "lots"}},
        {"specifications": {"ram_gb": 100000}},
        {"specifications": {"operating_system": "TempleOS"}},
        {"weight_kg": 0},
        {"warranty_status": "active", "warranty_expires_on": "2001-01-01"},
        {"brand": ""},
    ],
)
def test_invalid_devices_are_rejected(api, changes):
    result = api.post("/devices", {**DEVICE, **changes}, expect=422)
    assert result["message"]
    assert api.get("/devices") == []


def test_the_category_of_a_device_cannot_change(api):
    device = api.device()
    api.call("PUT", f"/devices/{device['id']}", 422, json={**DEVICE, "category": "toaster"})


def test_today_counts_for_users_ahead_of_the_server(api):
    """Early in the morning in India it is still yesterday for a server that runs in UTC."""
    path = f"/devices/{api.device()['id']}/usage"
    api.post(path, {"event": "repaired", "occurred_on": str(latest_today())}, expect=201)
    api.post(path, {"event": "in_use", "occurred_on": str(latest_today() + timedelta(days=1))}, expect=422)


def test_usage_history_follows_a_sensible_order(api):
    device = api.device()
    path = f"/devices/{device['id']}/usage"
    today = date.today()
    api.post(path, {"event": "in_use", "occurred_on": str(today)}, expect=422)
    api.post(path, {"event": "repaired", "occurred_on": str(today + timedelta(days=2))}, expect=422)
    api.post(path, {"event": "repaired", "occurred_on": str(today - timedelta(days=30))}, expect=201)
    api.post(path, {"event": "in_use", "occurred_on": str(today - timedelta(days=31))}, expect=422)
    result = api.post(path, {"event": "in_use", "occurred_on": str(today), "expected_additional_years": 2}, expect=201)
    assert [entry["event"] for entry in result["usage_history"]] == ["repaired", "in_use"]
    api.post(path, {"event": "recycled", "occurred_on": str(today)}, expect=201)
    api.post(path, {"event": "repaired", "occurred_on": str(today)}, expect=422)

    undone = api.call("DELETE", f"{path}/latest")
    assert [entry["event"] for entry in undone["usage_history"]] == ["repaired", "in_use"]
