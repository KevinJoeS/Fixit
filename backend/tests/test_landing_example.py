"""The worked example on the landing page is what the rules really return, not invented text.

After a deliberate rule change, refresh it with: UPDATE_EXAMPLE=1 pytest tests/test_landing_example.py
"""

import json
import os
from pathlib import Path

from tests.support import Api

EXAMPLE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "content" / "example.json"
# Made-up prices, and the page says so.
COSTS = {
    "repair_cost": {"amount": 40, "source": "user_estimate"},
    "replacement_cost": {"amount": 800, "source": "user_estimate"},
    "parts_availability": "available",
    "years_after_repair": 3,
    "years_new_device": 5,
    "meets_needs": "yes",
    "reliability": "none",
}


def test_the_landing_page_example_is_current(client):
    user = Api(client)
    device = user.device(purchase_year=None, approximate_age_years=3)
    session = user.start(device["id"])
    screen = session["current_question"]
    session = user.diagnosed(device["id"])
    assessment = user.post("/repair-assessment/preview", {"session_id": session["id"], **COSTS})
    answered = {question["key"]: question for question in session["answered"]}
    current = {
        "problem": session["problem"],
        "screen": screen,
        "question": answered["other_charger"],
        "faults": session["faults"],
        "assessment": assessment,
    }
    if os.environ.get("UPDATE_EXAMPLE"):
        EXAMPLE.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert json.loads(EXAMPLE.read_text(encoding="utf-8")) == current, __doc__
