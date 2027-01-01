"""Fictional sample data for FixIt hackathon demo mode."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device, User
from app.schemas.device import DeviceIn
from app.services import devices


SAMPLE_DEVICES = [
    {
        "brand": "Dell",
        "model": "Inspiron 15",
        "purchase_year": 2021,
        "condition": "worn",
        "warranty_status": "expired",
        "usage_notes": "DEMO DATA: battery drains quickly and the laptop overheats during normal use.",
    },
    {
        "brand": "HP",
        "model": "Pavilion 14",
        "purchase_year": 2022,
        "condition": "good",
        "warranty_status": "expired",
        "usage_notes": "DEMO DATA: startup is slow; used for browsing and coursework.",
    },
    {
        "brand": "Lenovo",
        "model": "IdeaPad 3",
        "purchase_year": 2020,
        "condition": "damaged",
        "warranty_status": "none",
        "usage_notes": "DEMO DATA: hinge is loose; the screen still works.",
    },
    {
        "brand": "ASUS",
        "model": "VivoBook 15",
        "purchase_year": 2023,
        "condition": "like_new",
        "warranty_status": "active",
        "usage_notes": "DEMO DATA: fictional laptop in good condition, used for office work.",
    },
    {
        "brand": "Acer",
        "model": "Aspire 5",
        "purchase_year": 2019,
        "condition": "worn",
        "warranty_status": "expired",
        "usage_notes": "DEMO DATA: fan noise and intermittent charging issues.",
    },
]


def seed_demo_data(db: Session, user: User) -> int:
    """Create the five fictional laptops only if the demo database is empty."""
    if db.scalar(select(Device.id).limit(1)) is not None:
        return 0

    if not user.name:
        user.name = "FixIt Demo User"

    for item in SAMPLE_DEVICES:
        devices.create(db, user, DeviceIn(category="laptop", **item))
    return len(SAMPLE_DEVICES)
