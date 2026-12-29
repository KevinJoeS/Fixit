import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Record
from app.models.device import Device, one_of
from app.models.diagnosis import DiagnosticSession

OUTCOMES = ("repair_recommended", "professional_inspection_required", "replacement_may_be_more_economical")
REPAIR_COST_SOURCES = ("technician_quote", "user_estimate")
REPLACEMENT_COST_SOURCES = ("seen_price", "user_estimate")


class RepairEstimate(Record, Base):
    __tablename__ = "repair_estimates"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    source: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount"),
        CheckConstraint(one_of("source", REPAIR_COST_SOURCES), name="source"),
    )


class ReplacementEstimate(Record, Base):
    __tablename__ = "replacement_estimates"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3))
    source: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(one_of("source", REPLACEMENT_COST_SOURCES), name="source"),
    )


class RepairAssessment(Record, Base):
    __tablename__ = "repair_assessments"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), index=True)
    repair_estimate_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("repair_estimates.id", ondelete="SET NULL"))
    replacement_estimate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("replacement_estimates.id", ondelete="SET NULL")
    )
    outcome: Mapped[str] = mapped_column(String(40))
    cost_ratio: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    inputs: Mapped[dict[str, Any]]
    result: Mapped[dict[str, Any]]

    device: Mapped[Device] = relationship()
    session: Mapped[DiagnosticSession] = relationship()

    __table_args__ = (CheckConstraint(one_of("outcome", OUTCOMES), name="outcome"),)


class RepairReport(Record, Base):
    """A frozen copy of everything the report shows, plus the generated PDF."""

    __tablename__ = "repair_reports"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), index=True)
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("repair_assessments.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any]]
    pdf_key: Mapped[str] = mapped_column(String(200))
