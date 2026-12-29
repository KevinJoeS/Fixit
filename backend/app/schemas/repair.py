import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import ApiModel, OutModel, Stamped
from app.schemas.device import AlertOut, AnalysisOut, Condition, SpecificationOut, WarrantyStatus
from app.schemas.diagnosis import FaultOut, ProblemOut, SessionStatus, SessionSummary, StepOut

Outcome = Literal["repair_recommended", "professional_inspection_required", "replacement_may_be_more_economical"]
Parts = Literal["available", "limited", "unavailable", "unknown"]
MeetsNeeds = Literal["yes", "partly", "no", "unknown"]
Reliability = Literal["none", "some", "serious", "unknown"]
Money = Annotated[Decimal, Field(ge=0, le=100_000_000, decimal_places=2)]
Years = Annotated[Decimal, Field(gt=0, le=30, decimal_places=1)]


class RepairCostIn(ApiModel):
    amount: Money
    source: Literal["technician_quote", "user_estimate"]


class ReplacementCostIn(ApiModel):
    amount: Annotated[Decimal, Field(gt=0, le=100_000_000, decimal_places=2)]
    source: Literal["seen_price", "user_estimate"]


class AssessmentIn(ApiModel):
    session_id: uuid.UUID
    repair_cost: RepairCostIn | None = None
    replacement_cost: ReplacementCostIn | None = None
    parts_availability: Parts = "unknown"
    years_after_repair: Years | None = None
    years_new_device: Years | None = None
    meets_needs: MeetsNeeds = "unknown"
    reliability: Reliability = "unknown"


class CostOut(OutModel):
    amount: float
    source: Literal["technician_quote", "seen_price", "user_estimate"]


class AssessmentInputs(OutModel):
    repair_cost: CostOut | None = None
    replacement_cost: CostOut | None = None
    parts_availability: Parts = "unknown"
    years_after_repair: float | None = None
    years_new_device: float | None = None
    meets_needs: MeetsNeeds = "unknown"
    reliability: Reliability = "unknown"


class FactorOut(OutModel):
    key: str
    label: str
    finding: str
    leans: Literal["repair", "replacement", "neutral", "unknown"]
    weight: int


class ComparisonRow(OutModel):
    factor: str
    repair: str
    replacement: str


class SwitchPoint(OutModel):
    amount: float
    ratio: float


class RepairOptionOut(OutModel):
    fault: str
    status: str
    repair: str
    cost: Literal["free", "part", "service"]


class AssessmentResult(OutModel):
    outcome: Outcome
    headline: str
    reasons: list[str]
    cost_ratio: float | None
    factors: list[FactorOut]
    comparison: list[ComparisonRow]
    switch_point: SwitchPoint | None
    uncertainties: list[str]
    needs_verification: bool
    repair_options: list[RepairOptionOut]
    potential_waste_avoided_kg: float
    waste_basis: str
    currency: str


class AssessmentOut(Stamped):
    session_id: uuid.UUID
    device_id: uuid.UUID
    inputs: AssessmentInputs
    result: AssessmentResult


class GenerateReportIn(ApiModel):
    session_id: uuid.UUID
    assessment_id: uuid.UUID | None = None


class ReportSummary(Stamped):
    title: str
    session_id: uuid.UUID
    device_id: uuid.UUID
    device_name: str
    outcome: Outcome | None


class ReportOwner(OutModel):
    name: str


class ReportDevice(OutModel):
    name: str
    category_name: str
    age_years: float
    purchase_year: int | None
    condition: Condition
    warranty_status: WarrantyStatus
    warranty_expires_on: date | None
    usage_profile_label: str | None
    usage_notes: str | None
    specifications: list[SpecificationOut]


class ReportImage(OutModel):
    id: uuid.UUID
    view_label: str
    analysis: AnalysisOut | None


class ReportAnswer(OutModel):
    question: str
    answer: str | None
    source: Literal["user", "description", "device"] | None


class ReportAssessment(AssessmentResult):
    inputs: AssessmentInputs


class RecommendationOut(OutModel):
    outcome: Outcome | None
    headline: str
    reasons: list[str]


class ReportSnapshot(OutModel):
    """What was known when the report was made. Reports are never recalculated, so any field
    added here later needs a default, or older reports could no longer be read."""

    generated_at: datetime
    owner: ReportOwner
    device: ReportDevice
    status: SessionStatus
    problem: ProblemOut
    images: list[ReportImage]
    answers: list[ReportAnswer]
    faults: list[FaultOut]
    alerts: list[AlertOut]
    summary: str
    summary_method: Literal["llm", "rules"]
    steps: list[StepOut]
    technician_questions: list[str]
    uncertainties: list[str]
    assessment: ReportAssessment | None
    recommendation: RecommendationOut | None = None
    disclaimer: str


class ReportOut(ReportSummary):
    snapshot: ReportSnapshot


class DashboardSummary(OutModel):
    devices: int
    devices_assessed: int
    sessions_total: int
    sessions_in_progress: int
    open_alerts: int
    recent_sessions: list[SessionSummary]
    recent_reports: list[ReportSummary]


class DeviceImpact(OutModel):
    device_id: uuid.UUID
    name: str
    state: Literal["not_assessed", "assessed", "repaired", "kept_in_use", "replaced", "recycled"]
    weight_kg: float
    weight_is_assumption: bool
    additional_years: float | None


class ImpactOut(OutModel):
    devices_assessed: int
    devices_repaired: int
    devices_kept_in_use: int
    devices_replaced: int
    waste_avoided_kg: float
    potential_waste_kg: float
    additional_years: float
    outcomes: dict[Outcome, int]
    devices: list[DeviceImpact]
    notes: list[str]
    as_of: datetime
