import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Record
from app.models.device import Device, DeviceImage, one_of

SESSION_STATUSES = ("in_progress", "completed", "safety_stopped")
FAULT_STATUSES = (
    "possible",
    "supported",
    "less_likely",
    "ruled_out",
    "unknown",
    "professional_inspection",
)


class DiagnosticRule(Record, Base):
    """Versioned copy of each rule file entry, so old evidence can name the rule that produced it."""

    __tablename__ = "diagnostic_rules"

    category: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(20))
    key: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(16))
    definition: Mapped[dict[str, Any]]
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (
        UniqueConstraint("category", "kind", "key", "version", name="uq_diagnostic_rules_identity"),
        Index("ix_diagnostic_rules_active", "category", "kind", "active"),
    )


class Problem(Record, Base):
    __tablename__ = "problems"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(Text)
    problem_key: Mapped[str | None] = mapped_column(String(60))
    group_key: Mapped[str | None] = mapped_column(String(40))
    symptoms: Mapped[list[dict[str, Any]]] = mapped_column(default=list)
    # Likely problems when the description fits several, and answers it already contains.
    candidates: Mapped[list[str]] = mapped_column(default=list)
    early_answers: Mapped[dict[str, Any]] = mapped_column(default=dict)
    extraction_method: Mapped[str] = mapped_column(String(20))
    extraction_note: Mapped[str | None] = mapped_column(Text)


class DiagnosticSession(Record, Base):
    __tablename__ = "diagnostic_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    problem_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    summary: Mapped[str | None] = mapped_column(Text)
    summary_method: Mapped[str | None] = mapped_column(String(20))
    finished_at: Mapped[datetime | None]

    device: Mapped[Device] = relationship()
    problem: Mapped[Problem] = relationship(cascade="all, delete-orphan", single_parent=True)
    questions: Mapped[list["DiagnosticQuestion"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="DiagnosticQuestion.position",
    )
    faults: Mapped[list["PossibleFault"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True, order_by="PossibleFault.position"
    )
    alerts: Mapped[list["SafetyAlert"]] = relationship(order_by="SafetyAlert.created_at", viewonly=True)
    images: Mapped[list[DeviceImage]] = relationship(order_by=DeviceImage.created_at, viewonly=True)

    __table_args__ = (CheckConstraint(one_of("status", SESSION_STATUSES), name="status"),)


class DiagnosticQuestion(Record, Base):
    """A question as it was shown in one session."""

    __tablename__ = "diagnostic_questions"

    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"))
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("diagnostic_rules.id", ondelete="SET NULL"))
    question_key: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    help_text: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10))
    options: Mapped[list[dict[str, Any]]]
    reason: Mapped[str | None] = mapped_column(Text)

    session: Mapped[DiagnosticSession] = relationship(back_populates="questions")
    answer: Mapped["UserAnswer | None"] = relationship(
        back_populates="question", cascade="all, delete-orphan", passive_deletes=True, uselist=False, lazy="selectin"
    )

    __table_args__ = (UniqueConstraint("session_id", "question_key", name="uq_diagnostic_questions_session_key"),)


class UserAnswer(Record, Base):
    __tablename__ = "user_answers"

    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_questions.id", ondelete="CASCADE"), unique=True
    )
    values: Mapped[list[str]]
    # "user" answered it, "description" was read from their text, "device" came from the device record.
    source: Mapped[str] = mapped_column(String(20))
    quote: Mapped[str | None] = mapped_column(Text)

    question: Mapped[DiagnosticQuestion] = relationship(back_populates="answer")

    __table_args__ = (CheckConstraint(one_of("source", ("user", "description", "device")), name="source"),)


class PossibleFault(Record, Base):
    __tablename__ = "possible_faults"

    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"))
    fault_key: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(30))
    position: Mapped[int] = mapped_column(Integer)
    uncertainties: Mapped[list[str]] = mapped_column(default=list)
    next_steps: Mapped[list[str]] = mapped_column(default=list)

    session: Mapped[DiagnosticSession] = relationship(back_populates="faults")
    evidence: Mapped[list["DiagnosticEvidence"]] = relationship(
        back_populates="fault",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="DiagnosticEvidence.position",
        lazy="selectin",
    )

    __table_args__ = (
        UniqueConstraint("session_id", "fault_key", name="uq_possible_faults_session_key"),
        CheckConstraint(one_of("status", FAULT_STATUSES), name="status"),
    )


class DiagnosticEvidence(Record, Base):
    __tablename__ = "diagnostic_evidence"

    fault_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("possible_faults.id", ondelete="CASCADE"), index=True)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("diagnostic_rules.id", ondelete="SET NULL"))
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_questions.id", ondelete="CASCADE"), index=True
    )
    image_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("image_analyses.id", ondelete="CASCADE"), index=True
    )
    direction: Mapped[str] = mapped_column(String(12))
    strength: Mapped[int] = mapped_column(SmallInteger)
    statement: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)

    fault: Mapped[PossibleFault] = relationship(back_populates="evidence")

    __table_args__ = (
        CheckConstraint(one_of("direction", ("supports", "weakens", "rules_out")), name="direction"),
        CheckConstraint("strength IN (1, 2)", name="strength"),
    )


class SafetyAlert(Record, Base):
    __tablename__ = "safety_alerts"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("diagnostic_sessions.id", ondelete="CASCADE"), index=True
    )
    image_analysis_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("image_analyses.id", ondelete="CASCADE"))
    rule_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("diagnostic_rules.id", ondelete="SET NULL"))
    condition_key: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text)
    actions: Mapped[list[str]] = mapped_column(default=list)
    trigger: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None]
    resolution: Mapped[str | None] = mapped_column(String(300))

    __table_args__ = (
        CheckConstraint(one_of("severity", ("critical", "caution")), name="severity"),
        Index("ix_safety_alerts_device_open", "device_id", "resolved_at"),
    )
