"""FixIt has no sign-in: one local profile owns everything."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models import User
from tests.support import Api


def test_everything_works_without_signing_in(client):
    api = Api(client)
    assert api.get("/profile") == {"name": "", "currency": "USD"}
    device = api.device()
    assert [item["id"] for item in api.get("/devices")] == [device["id"]]


def test_the_profile_can_be_changed_and_the_name_is_optional(api):
    body = {"name": "  Asha R ", "currency": "eur"}
    assert api.call("PUT", "/profile", json=body) == {"name": "Asha R", "currency": "EUR"}
    assert api.call("PUT", "/profile", json={"currency": "INR"}) == {"name": "", "currency": "INR"}
    assert api.get("/profile") == {"name": "", "currency": "INR"}


@pytest.mark.parametrize(("body", "field"), [({"currency": "XXX"}, "currency"), ({"name": "Asha"}, "currency")])
def test_an_invalid_profile_is_explained(api, body, field):
    assert field in api.call("PUT", "/profile", 422, json=body)["fields"]


def test_the_newest_of_several_old_accounts_is_used(api, db):
    api.device()
    db.add(User(name="Newer", currency="EUR", created_at=datetime.now(UTC) + timedelta(days=1)))
    db.commit()
    assert api.get("/profile")["name"] == "Newer"
    assert api.get("/devices") == []
