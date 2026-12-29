import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.diagnostic_rules.loader import Planning, SpecField, UsageProfile
from app.schemas.common import ApiModel, OutModel, ShortText, Stamped
from app.utils.dates import latest_today

Condition = Literal["like_new", "good", "worn", "damaged"]
WarrantyStatus = Literal["active", "expired", "none", "unknown"]
UsageEvent = Literal["repaired", "in_use", "replaced", "recycled"]


class DeviceIn(ApiModel):
    category: Annotated[str, Field(max_length=40)]
    brand: Annotated[str, Field(min_length=1, max_length=80)]
    model: ShortText
    purchase_year: Annotated[int, Field(ge=1990)] | None = None
    approximate_age_years: Annotated[Decimal, Field(ge=0, le=50, decimal_places=1)] | None = None
    weight_kg: Annotated[Decimal, Field(gt=0, le=500, decimal_places=2)] | None = None
    condition: Condition
    warranty_status: WarrantyStatus
    warranty_expires_on: date | None = None
    usage_profile: Annotated[str, Field(max_length=40)] | None = None
    usage_notes: Annotated[str, Field(max_length=1000)] | None = None
    specifications: dict[str, str | int] = {}

    @model_validator(mode="after")
    def check_dates(self) -> "DeviceIn":
        if self.purchase_year is None and self.approximate_age_years is None:
            raise ValueError("Give the purchase year or an approximate age")
        if self.purchase_year is not None and self.purchase_year > latest_today().year:
            raise ValueError("The purchase year cannot be in the future")
        return self


class SpecificationOut(OutModel):
    key: str
    label: str
    value: str
    unit: str | None


class UsageEventIn(ApiModel):
    event: UsageEvent
    occurred_on: date
    expected_additional_years: Annotated[Decimal, Field(gt=0, le=30, decimal_places=1)] | None = None
    note: Annotated[str, Field(max_length=500)] | None = None

    @model_validator(mode="after")
    def not_in_future(self) -> "UsageEventIn":
        if self.occurred_on > latest_today():
            raise ValueError("The date cannot be in the future")
        return self


class UsageEventOut(Stamped):
    event: UsageEvent
    occurred_on: date
    expected_additional_years: float | None
    note: str | None


class AlertOut(Stamped):
    device_id: uuid.UUID
    session_id: uuid.UUID | None
    condition_key: str
    severity: Literal["critical", "caution"]
    source: str
    title: str
    message: str
    actions: list[str]
    trigger: str | None
    resolved_at: datetime | None
    resolution: str | None


class ResolveAlertIn(ApiModel):
    reason: Literal["inspected", "mistake"]
    note: Annotated[str, Field(max_length=200)] | None = None


class DeviceOut(Stamped):
    updated_at: datetime
    category: str
    category_name: str
    name: str
    brand: str
    model: str
    purchase_year: int | None
    approximate_age_years: float | None
    age_years: float
    weight_kg: float | None
    condition: Condition
    warranty_status: WarrantyStatus
    warranty_expires_on: date | None
    usage_profile: str | None
    usage_profile_label: str | None
    usage_notes: str | None
    specifications: list[SpecificationOut]
    usage_history: list[UsageEventOut]
    open_alerts: list[AlertOut]


class BoxOut(OutModel):
    x: float
    y: float
    width: float
    height: float


class FindingOut(OutModel):
    id: str
    damage_class: str
    label: str
    certainty: Literal["visible", "possible"]
    confidence: float | None
    confidence_note: str
    location: BoxOut | None
    evidence: str
    consequences: str
    next_action: str
    uncertainty: str
    review: Literal["confirmed", "rejected"] | None


class AnalysisOut(Stamped):
    status: Literal["completed", "unavailable", "failed"]
    provider: str
    model: str | None
    summary: str
    findings: list[FindingOut]
    quality_notes: list[str]
    limitations: list[str]


class ReviewFindingIn(ApiModel):
    finding_id: str
    review: Literal["confirmed", "rejected"]


class ImageOut(Stamped):
    device_id: uuid.UUID
    session_id: uuid.UUID | None
    view: str
    view_label: str
    original_name: str
    width: int
    height: int
    analysis: AnalysisOut | None


class ImageViewOut(OutModel):
    key: str
    label: str
    guidance: str


class ProblemGroupOut(OutModel):
    key: str
    label: str
    problems: list[str]


class CategoryOut(OutModel):
    slug: str
    name: str
    specifications: list[SpecField]
    usage_profiles: list[UsageProfile]
    image_views: list[ImageViewOut]
    planning: Planning
    problem_groups: list[ProblemGroupOut]
