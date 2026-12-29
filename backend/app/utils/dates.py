"""Dates given by users, who may live in another time zone than the server."""

from datetime import date, datetime, timedelta, timezone


def latest_today() -> date:
    """The newest day that has begun somewhere on earth. Up to this day, a date is not in the future."""
    return datetime.now(timezone(timedelta(hours=14))).date()
