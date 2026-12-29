"""Adds sample data to an empty FixIt through the running API, so that every page has something to show.

Everything in here is made up: the devices, the answers and above all the amounts. They are
no real repair cases and no market prices. The note on every device says so.
"""

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

CURRENCY = "INR"
NOTE = "Sample data for a demonstration. The amounts are made up."

Call = Callable[..., Any]  # (method, path, body=None) -> decoded JSON

CASES: list[dict[str, Any]] = [
    {
        "title": "Slow laptop with a hard disk: repaired and in use again",
        "device": {
            "brand": "Acer",
            "model": "Aspire 5 A515",
            "purchase_year": 2021,
            "condition": "good",
            "warranty_status": "expired",
            "usage_profile": "office",
            "specifications": {"operating_system": "Windows 11", "ram_gb": 8, "storage_type": "Hard disk"},
        },
        "description": "Over the last year my laptop has become really slow.",
        "answers": {
            "load_check": "disk",
            "storage_space": "plenty",
            "slow_since": "gradual",
            "drive_warning": "no",
            "heat_level": "normal",
            "security_scan": "clean",
        },
        "costs": {
            "repair_cost": {"amount": 4500, "source": "user_estimate"},
            "replacement_cost": {"amount": 40000, "source": "user_estimate"},
            "parts_availability": "available",
            "meets_needs": "yes",
            "reliability": "none",
        },
        "usage": [("repaired", 90, None), ("in_use", 7, 3)],
    },
    {
        "title": "Worn battery: a repair is recommended, but not done yet",
        "device": {
            "brand": "HP",
            "model": "Pavilion 14",
            "purchase_year": 2022,
            "condition": "good",
            "warranty_status": "expired",
            "usage_profile": "everyday",
            "weight_kg": 1.5,
            "specifications": {"operating_system": "Windows 11", "ram_gb": 16, "storage_type": "SSD"},
        },
        "description": "The battery drains really fast, it only lasts an hour now.",
        "answers": {"battery_health": "worn", "load_check": "nothing", "drain_when": "always", "battery_jump": "yes"},
        "costs": {
            "repair_cost": {"amount": 5500, "source": "user_estimate"},
            "replacement_cost": {"amount": 48000, "source": "user_estimate"},
            "parts_availability": "available",
            "meets_needs": "yes",
            "reliability": "none",
        },
    },
    {
        "title": "Old laptop with a broken screen: replaced",
        "device": {
            "brand": "Dell",
            "model": "Inspiron 15 3567",
            "purchase_year": 2017,
            "condition": "damaged",
            "warranty_status": "expired",
            "usage_profile": "office",
            "specifications": {"operating_system": "Windows 10", "ram_gb": 4, "storage_type": "Hard disk"},
        },
        "description": "I dropped my laptop and the screen is cracked.",
        "answers": {"screen_marks": "yes", "lid_angle": "no", "external_display": "normal", "casing_gap": "closed"},
        "costs": {
            "repair_cost": {"amount": 14000, "source": "user_estimate"},
            "replacement_cost": {"amount": 24000, "source": "user_estimate"},
            "parts_availability": "limited",
            "meets_needs": "partly",
            "reliability": "serious",
        },
        "usage": [("replaced", 20, None)],
    },
    {
        "title": "Bulging case: stopped for safety",
        "device": {
            "brand": "Lenovo",
            "model": "IdeaPad 330",
            "purchase_year": 2018,
            "condition": "worn",
            "warranty_status": "expired",
            "usage_profile": "everyday",
            "specifications": {"operating_system": "Windows 10", "ram_gb": 8},
        },
        "description": "The bottom of my laptop is bulging and the trackpad has popped up.",
    },
    {
        "title": "Wi-Fi drops: a check that is still open",
        "device": {
            "brand": "Asus",
            "model": "VivoBook 15",
            "purchase_year": 2024,
            "condition": "like_new",
            "warranty_status": "active",
            "usage_profile": "technical",
            "specifications": {"operating_system": "Linux", "ram_gb": 16, "storage_type": "SSD"},
        },
        "description": "Wi-Fi keeps disconnecting on this laptop while my phone works fine.",
        "answers": {"other_network": "yes"},
        "answer_at_most": 2,
    },
]


class DemoError(Exception):
    """The sample data could not be added. The message says why."""


def http_client(base_url: str) -> Call:
    """A small JSON client, so that the demo needs nothing beyond the standard library."""

    def call(method: str, path: str, body: Any = None) -> Any:
        headers = {"Content-Type": "application/json"}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"{base_url}{path}", data, headers, method=method)  # noqa: S310 - own API
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                return json.load(response)
        except urllib.error.HTTPError as error:
            try:
                message = json.load(error)["message"]
            except (ValueError, KeyError):
                message = error.reason
            raise DemoError(f"{method} {path}: {message}") from None
        except OSError as error:
            raise DemoError(f"FixIt does not answer at {base_url} ({error}). Start the backend first.") from None

    return call


def _check(call: Call, device_id: str, case: dict[str, Any]) -> dict[str, Any]:
    """Runs one check and answers the way the imaginary owner would."""
    session = call("POST", "/diagnosis/start", {"device_id": device_id, "description": case["description"]})
    for _ in range(case.get("answer_at_most", 30)):
        question = session["current_question"]
        if question is None:
            break
        key = question["key"]
        value = "none" if key == "safety_screen" else case.get("answers", {}).get(key, "unsure")
        session = call("POST", f"/diagnosis/{session['id']}/answer", {"question_key": key, "values": [value]})
    return session


def fill(call: Call) -> list[str]:
    """Creates the sample cases. Returns one line for each. Real and made-up devices are never mixed."""
    if call("GET", "/devices"):
        raise DemoError("FixIt already has devices. Sample data can only be added while it is empty.")
    today = date.today()
    call("PUT", "/profile", {"name": call("GET", "/profile")["name"], "currency": CURRENCY})
    lines = []
    for case in CASES:
        device = call("POST", "/devices", {"category": "laptop", "usage_notes": NOTE, **case["device"]})
        session = _check(call, device["id"], case)
        if case.get("costs"):
            call("POST", "/repair-assessment", {"session_id": session["id"], **case["costs"]})
        if session["status"] != "in_progress":
            call("POST", "/reports/generate", {"session_id": session["id"]})
        for event, days_ago, years in case.get("usage", []):
            body = {"event": event, "occurred_on": str(today - timedelta(days=days_ago)), "note": NOTE}
            call("POST", f"/devices/{device['id']}/usage", {**body, "expected_additional_years": years})
        lines.append(f"{device['brand']} {device['model']}: {case['title']}")
    return lines
