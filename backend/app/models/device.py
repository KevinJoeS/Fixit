import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Record

CONDITIONS = ("like_new", "good", "worn", "damaged")
WARRANTY_STATUSES = ("active", "expired", "none", "unknown")
USAGE_EVENTS = ("repaired", "in_use", "replaced", "recycled")


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Device(Record, Base):
    __tablename__ = "devices"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(40))
    brand: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(120))
    purchase_year: Mapped[int | None] = mapped_column(Integer)
    approximate_age_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    condition: Mapped[str] = mapped_column(String(20))
    warranty_status: Mapped[str] = mapped_column(String(20))
    warranty_expires_on: Mapped[date | None] = mapped_column(Date)
    usage_profile: Mapped[str | None] = mapped_column(String(40))
    usage_notes: Mapped[str | None] = mapped_column(Text)

    user: Mapped["User"] = relationship(back_populates="devices")  # noqa: F821
    specifications: Mapped[list["DeviceSpecification"]] = relationship(
        back_populates="device", cascade="all, delete-orphan", passive_deletes=True, order_by="DeviceSpecification.key"
    )
    images: Mapped[list["DeviceImage"]] = relationship(
        back_populates="device", cascade="all, delete-orphan", passive_deletes=True, order_by="DeviceImage.created_at"
    )
    usage_history: Mapped[list["DeviceUsageHistory"]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="DeviceUsageHistory.occurred_on, DeviceUsageHistory.created_at",
    )

    __table_args__ = (
        CheckConstraint(one_of("condition", CONDITIONS), name="condition"),
        CheckConstraint(one_of("warranty_status", WARRANTY_STATUSES), name="warranty_status"),
        CheckConstraint("weight_kg IS NULL OR weight_kg > 0", name="weight_positive"),
    )


class DeviceSpecification(Record, Base):
    """One specification per row, so each device category can define its own fields."""

    __tablename__ = "device_specifications"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(60))
    value: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str | None] = mapped_column(String(20))

    device: Mapped[Device] = relationship(back_populates="specifications")

    __table_args__ = (UniqueConstraint("device_id", "key", name="uq_device_specifications_device_key"),)


class DeviceImage(Record, Base):
    __tablename__ = "device_images"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="SET NULL"), index=True
    )
    view: Mapped[str] = mapped_column(String(40))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    original_name: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)

    device: Mapped[Device] = relationship(back_populates="images")
    analyses: Mapped[list["ImageAnalysis"]] = relationship(
        back_populates="image",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ImageAnalysis.created_at",
        lazy="selectin",
    )


class ImageAnalysis(Record, Base):
    __tablename__ = "image_analyses"

    image_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("device_images.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(120))
    summary: Mapped[str] = mapped_column(Text)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    quality_notes: Mapped[list[str]] = mapped_column(default=list)
    limitations: Mapped[list[str]] = mapped_column(default=list)

    image: Mapped[DeviceImage] = relationship(back_populates="analyses")

    __table_args__ = (CheckConstraint(one_of("status", ("completed", "unavailable", "failed")), name="status"),)


class DeviceUsageHistory(Record, Base):
    """What actually happened to a device. Confirmed impact is counted only from these rows."""

    __tablename__ = "device_usage_history"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    event: Mapped[str] = mapped_column(String(20))
    occurred_on: Mapped[date] = mapped_column(Date)
    expected_additional_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    note: Mapped[str | None] = mapped_column(String(500))

    device: Mapped[Device] = relationship(back_populates="usage_history")

    __table_args__ = (
        CheckConstraint(one_of("event", USAGE_EVENTS), name="event"),
        Index("ix_device_usage_history_device_date", "device_id", "occurred_on"),
    )
