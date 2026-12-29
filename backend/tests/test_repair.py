"""Costs, repair against replacement, and the assessment API."""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.services.repairability.engine import FaultFact, RepairabilityEngine, RepairabilityInput
from app.services.replacement.engine import ComparisonInput, ReplacementEngine, cost_ratio
from tests.support import CHARGER_ANSWERS

NEUTRAL = ComparisonInput(
    repair_cost=Decimal(4000),
    replacement_cost=Decimal(40000),
    device_age_years=4,
    service_life_years=6,
    years_after_repair=2,
    years_new_device=5,
    parts_availability="unknown",
    warranty_active=False,
    accidental_damage=False,
    meets_needs="unknown",
    reliability="unknown",
)
ENGINE = ReplacementEngine()


@pytest.mark.parametrize(
    ("repair", "replacement", "expected"),
    [("2500", "50000", 5.0), ("333.33", "1000", 33.3), ("0", "100", 0.0), ("150", "100", 150.0), ("1", "3", 33.3)],
)
def test_repair_cost_ratio(repair, replacement, expected):
    assert cost_ratio(Decimal(repair), Decimal(replacement)) == expected


@pytest.mark.parametrize(
    ("changes", "limit"),
    [
        ({}, 50),
        ({"device_age_years": 2}, 60),
        ({"device_age_years": 9}, 40),
        ({"parts_availability": "limited", "reliability": "some"}, 30),
        (
            {"device_age_years": 9, "parts_availability": "limited", "meets_needs": "partly", "reliability": "serious"},
            0,
        ),
        ({"device_age_years": 2, "parts_availability": "available", "meets_needs": "yes", "reliability": "none"}, 70),
    ],
)
def test_every_other_factor_moves_the_limit(changes, limit):
    # 40% spread over two years costs the same per year as 100% over five, so that factor stays neutral.
    result = ENGINE.compare(replace(NEUTRAL, repair_cost=Decimal(16000), **changes))
    assert result.limit == limit
    assert result.leaning == ("repair" if limit > 45 else "balanced" if limit > 34 else "replacement")


@pytest.mark.parametrize(
    ("percent", "leaning"),
    [(5, "repair"), (44, "repair"), (45, "balanced"), (55, "balanced"), (56, "replacement"), (130, "replacement")],
)
def test_the_answer_changes_around_the_limit(percent, leaning):
    data = replace(NEUTRAL, years_after_repair=2.5, repair_cost=Decimal(400 * percent))
    assert ENGINE.compare(data).leaning == leaning


def test_the_ratio_never_decides_alone():
    # The same 40%, for four devices.
    data = replace(NEUTRAL, repair_cost=Decimal(16000))
    assert ENGINE.compare(data).leaning == "repair"
    assert ENGINE.compare(replace(data, device_age_years=9, years_after_repair=1)).leaning == "replacement"
    assert ENGINE.compare(replace(data, reliability="serious")).leaning == "replacement"
    assert ENGINE.compare(replace(data, meets_needs="no")).leaning == "replacement"


@pytest.mark.parametrize("percent", [76, 85, 95, 100])
def test_a_repair_near_the_price_of_a_new_device_is_never_recommended(percent):
    ideal = replace(
        NEUTRAL, repair_cost=Decimal(400 * percent), device_age_years=1, years_after_repair=5,
        parts_availability="available", warranty_active=True, meets_needs="yes", reliability="none",
    )  # fmt: skip
    assert ENGINE.compare(ideal).leaning == "replacement"
    assert ENGINE.compare(replace(ideal, repair_cost=Decimal(400 * 60))).leaning == "repair"


def test_some_answers_settle_it_at_any_price():
    for changes in ({"parts_availability": "unavailable"}, {"meets_needs": "no"}):
        result = ENGINE.compare(replace(NEUTRAL, repair_cost=Decimal(1), **changes))
        assert result.leaning == "replacement" and result.decisive_reason
        assert ENGINE.switch_point(replace(NEUTRAL, **changes)) is None


@pytest.mark.parametrize("missing", [{"repair_cost": None}, {"replacement_cost": None}])
def test_missing_costs_are_never_filled_in(missing):
    result = ENGINE.compare(replace(NEUTRAL, **missing))
    assert result.leaning == "insufficient" and result.ratio is None
    assert {factor.leans for factor in result.factors if factor.key in {"cost_ratio", "yearly_cost"}} == {"unknown"}


def test_the_switch_point_is_where_the_answer_changes():
    amount, percent = ENGINE.switch_point(NEUTRAL)
    assert ENGINE.compare(replace(NEUTRAL, repair_cost=amount)).leaning in {"repair", "balanced"}
    above = NEUTRAL.replacement_cost * Decimal(percent + 1) / 100
    assert ENGINE.compare(replace(NEUTRAL, repair_cost=above)).leaning == "replacement"
    # The explanation names the same point, whatever the current price is.
    for data in (NEUTRAL, replace(NEUTRAL, repair_cost=above)):
        assert f"up to about {percent:g}%." in ENGINE.compare(data).factors[0].finding


def test_every_factor_is_explained():
    factors = ENGINE.compare(NEUTRAL).factors
    assert [f.key for f in factors] == [
        "cost_ratio", "yearly_cost", "age", "parts", "warranty", "performance", "reliability",
    ]  # fmt: skip
    assert all(factor.finding.endswith(".") for factor in factors)


SUPPORTED = FaultFact("Faulty charger", "supported", "part", "Replace the charger.")
FREE = FaultFact("Driver problem", "supported", "free", "Update the driver.")
INSIDE = FaultFact("Main board fault", "professional_inspection", "service", "Have it tested.")
CRACK = FaultFact("Display panel damage", "supported", "service", "Replace the panel.", explains_problem=False)
BASE = RepairabilityInput([], [], [], has_technician_quote=False, warranty_active=False)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"faults": [SUPPORTED]}, "repairable"),
        ({"faults": [FREE]}, "self_service"),
        ({"faults": [INSIDE, SUPPORTED]}, "needs_inspection"),
        ({"faults": []}, "needs_inspection"),
        ({"faults": [replace(SUPPORTED, status="possible")]}, "needs_inspection"),
        # Separate damage does not explain the reported problem, so it settles nothing.
        ({"faults": [CRACK]}, "needs_inspection"),
        ({"faults": [FREE, CRACK]}, "self_service"),
        # A photo alone never makes a device repairable or not.
        ({"faults": [], "unconfirmed_damage": ["Cracked screen"]}, "needs_inspection"),
        ({"faults": [INSIDE], "has_technician_quote": True}, "repairable"),
        ({"faults": [SUPPORTED], "critical_alerts": ["Smoke"], "has_technician_quote": True}, "unsafe"),
    ],
)
def test_repairability_needs_evidence_and_safety(changes, expected):
    result = RepairabilityEngine().assess(replace(BASE, **changes))
    assert result.feasibility == expected and result.reasons


# Through the API


def _body(session: dict, repair: float | None = None, replacement: float | None = None, **extra) -> dict:
    body = {"session_id": session["id"], **extra}
    if repair is not None:
        body["repair_cost"] = {"amount": repair, "source": "user_estimate"}
    if replacement is not None:
        body["replacement_cost"] = {"amount": replacement, "source": "seen_price"}
    return body


def test_each_of_the_three_outcomes_can_be_reached(api):
    session = api.diagnosed()
    preview = "/repair-assessment/preview"
    assert api.post(preview, _body(session))["outcome"] == "professional_inspection_required"
    assert api.post(preview, _body(session, 1500, 45000))["outcome"] == "repair_recommended"
    costly = api.post(preview, _body(session, 30000, 45000, reliability="serious"))
    assert costly["outcome"] == "replacement_may_be_more_economical"
    assert costly["potential_waste_avoided_kg"] == 0


def test_a_preview_is_not_stored_but_an_assessment_is(api):
    session = api.diagnosed()
    api.post("/repair-assessment/preview", _body(session, 1500, 45000))
    assert api.get(f"/diagnosis/{session['id']}/assessment") is None
    saved = api.post("/repair-assessment", _body(session, 1500, 45000), expect=201)
    assert api.get(f"/repair-assessment/{saved['id']}") == saved
    assert api.get(f"/diagnosis/{session['id']}/assessment") == saved


def test_the_result_shows_its_working(api):
    session = api.diagnosed()
    result = api.post("/repair-assessment", _body(session, 1500, 45000), expect=201)["result"]
    assert result["cost_ratio"] == 3.3
    rows = {row["factor"]: (row["repair"], row["replacement"]) for row in result["comparison"]}
    assert rows["Estimated cost"] == ("INR 1,500", "INR 45,000")
    assert {"Expected useful life", "Parts availability", "Performance", "Environmental impact"} <= set(rows)
    assert result["switch_point"]["amount"] > 1500
    assert result["needs_verification"]
    assert any("your own estimate" in note for note in result["uncertainties"])
    assert result["repair_options"][0]["fault"] == "Faulty or underpowered charger"
    assert "planning assumption" in result["waste_basis"]


def test_a_technician_quote_settles_an_internal_fault(api):
    session = api.start(api.device()["id"], "My laptop won't turn on")
    answers = {**CHARGER_ANSWERS, "power_response": "nothing", "charger_light": "lit", "other_charger": "same"}
    session = api.run(session, answers)
    assert session["faults"][0]["status"] == "professional_inspection"
    body = _body(session, 6000, 45000)
    preview = "/repair-assessment/preview"
    assert api.post(preview, body)["outcome"] == "professional_inspection_required"
    body["repair_cost"]["source"] = "technician_quote"
    assert api.post(preview, body)["outcome"] == "repair_recommended"


def test_an_open_safety_alert_overrides_any_price(api):
    device = api.device()["id"]
    session = api.start(device, "The battery is swollen")
    body = _body(session, 10, 45000)
    body["repair_cost"]["source"] = "technician_quote"
    result = api.post("/repair-assessment", body, expect=201)["result"]
    assert result["outcome"] == "professional_inspection_required"
    assert result["repair_options"] == [] and result["switch_point"] is None


def test_an_active_warranty_comes_before_paying(api):
    device = api.device(warranty_status="active", warranty_expires_on="2090-01-01")
    result = api.post("/repair-assessment/preview", _body(api.diagnosed(device["id"])))
    assert result["outcome"] == "repair_recommended"
    assert any("warranty" in reason for reason in result["reasons"])


@pytest.mark.parametrize(
    ("description", "finding"),
    [
        ("My laptop is not charging", "may cover this repair"),
        ("I dropped my laptop and now it is not charging", "many warranties exclude accidental damage"),
    ],
)
def test_an_accident_weakens_the_warranty(api, description, finding):
    device = api.device(warranty_status="active", warranty_expires_on="2090-01-01")
    session = api.diagnosed(device["id"], description=description)
    factors = api.post("/repair-assessment/preview", _body(session, 1500, 45000))["factors"]
    assert finding in next(factor["finding"] for factor in factors if factor["key"] == "warranty")


def test_assessments_need_a_finished_session_and_valid_amounts(api):
    device = api.device()["id"]
    api.post("/repair-assessment", _body(api.start(device), 10, 100), expect=409)
    session = api.diagnosed(device)
    for body in (
        _body(session, -1, 100),
        _body(session, 10, 0),
        _body(session, 10.999, 100),
        _body(session, 10, 100, parts_availability="maybe"),
        {**_body(session), "repair_cost": {"amount": 10}},
    ):
        api.post("/repair-assessment", body, expect=422)
