"""Combines the repairability and replacement engines into one explained recommendation."""

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.diagnostic_rules.loader import CategoryRules
from app.models import (
    DiagnosticSession,
    RepairAssessment,
    RepairEstimate,
    ReplacementEstimate,
    User,
)
from app.schemas.repair import (
    AssessmentIn,
    AssessmentOut,
    AssessmentResult,
    ComparisonRow,
    FactorOut,
    RepairOptionOut,
    SwitchPoint,
)
from app.services import devices, images
from app.services.impact import engine as impact
from app.services.repairability.engine import FaultFact, RepairabilityEngine, RepairabilityInput
from app.services.replacement.engine import ComparisonInput, ComparisonResult, ReplacementEngine, years
from app.services.troubleshooting.service import DiagnosisService

MINIMUM_REMAINING_YEARS = 1.0

HEADLINES = {
    "repair_recommended": "Repair recommended",
    "professional_inspection_required": "Professional inspection required",
    "replacement_may_be_more_economical": "Replacement may be more economical",
}


def money(amount: Decimal | float | None, currency: str) -> str:
    if amount is None:
        return "Not entered"
    value = Decimal(amount)
    return f"{currency} {value:,.0f}" if value == value.to_integral_value() else f"{currency} {value:,.2f}"


class AssessmentService:
    def __init__(self, db: Session, diagnosis: DiagnosisService):
        self.db = db
        self.diagnosis = diagnosis
        self.repairability = RepairabilityEngine()
        self.replacement = ReplacementEngine()

    def evaluate(
        self, user: User, data: AssessmentIn, currency: str | None = None
    ) -> tuple[DiagnosticSession, AssessmentResult]:
        currency = currency or user.currency
        session = self.diagnosis.get(user, data.session_id)
        if session.status == "in_progress":
            raise Conflict("Finish the diagnostic questions first. The assessment builds on their result.")
        device = session.device
        category = self.diagnosis.category(session)
        planning = category.planning

        open_alerts = [a for a in devices.open_alerts(self.db, [device.id]) if a.severity == "critical"]
        faults = [
            FaultFact(fault.name, fault.status, fault.cost, fault.repair, fault.explains_problem)
            for fault in self.diagnosis.faults_out(session)
        ]
        unconfirmed = [
            damage.label
            for item in images.evidence_from(session.images)
            if not item.confirmed
            and item.certainty == "possible"
            and (damage := category.damage_class(item.damage_class))
        ]
        warranty_active = None if device.warranty_status == "unknown" else device.warranty_status == "active"
        has_quote = data.repair_cost is not None and data.repair_cost.source == "technician_quote"
        technical = self.repairability.assess(
            RepairabilityInput(
                faults=faults,
                critical_alerts=list(dict.fromkeys(alert.title for alert in open_alerts)),
                unconfirmed_damage=list(dict.fromkeys(unconfirmed)),
                has_technician_quote=has_quote,
                warranty_active=bool(warranty_active),
            )
        )

        age = devices.age_in_years(device)
        remaining = max(MINIMUM_REMAINING_YEARS, planning.service_life_years - age)
        years_after = float(data.years_after_repair or round(remaining, 1))
        years_new = float(data.years_new_device or planning.new_device_life_years)
        facts = ComparisonInput(
            repair_cost=data.repair_cost.amount if data.repair_cost else None,
            replacement_cost=data.replacement_cost.amount if data.replacement_cost else None,
            device_age_years=age,
            service_life_years=planning.service_life_years,
            years_after_repair=years_after,
            years_new_device=years_new,
            parts_availability=data.parts_availability,
            warranty_active=warranty_active,
            accidental_damage=_had_accident(session, category) or device.condition == "damaged",
            meets_needs=data.meets_needs,
            reliability=data.reliability,
        )
        comparison = self.replacement.compare(facts)
        outcome, reasons = self._decide(technical.feasibility, technical.reasons, comparison, bool(warranty_active))

        switch = None
        if technical.feasibility in {"repairable", "self_service"} and data.parts_availability != "unavailable":
            switch = self.replacement.switch_point(facts)
        weight = float(device.weight_kg or planning.weight_kg)
        uncertainties = self._uncertainties(data, years_assumed=data.years_after_repair is None, note=planning.note)
        result = AssessmentResult(
            outcome=outcome,
            headline=HEADLINES[outcome],
            reasons=reasons,
            cost_ratio=comparison.ratio,
            factors=[FactorOut.model_validate(factor) for factor in comparison.factors],
            comparison=self._table(currency, facts, comparison, weight, data.parts_availability),
            switch_point=SwitchPoint(amount=float(switch[0]), ratio=switch[1]) if switch else None,
            uncertainties=uncertainties,
            needs_verification=not has_quote or data.replacement_cost is None,
            repair_options=[
                RepairOptionOut(fault=fault.name, status=fault.status, repair=fault.repair, cost=fault.cost)
                for fault in faults
                if fault.status in {"supported", "professional_inspection", "possible"}
            ]
            if not open_alerts and session.status != "safety_stopped"
            else [],
            potential_waste_avoided_kg=weight if outcome == "repair_recommended" else 0,
            waste_basis=impact.basis(weight, device.weight_kg is None),
            currency=currency,
        )
        return session, result

    def reevaluate(self, user: User, assessment: RepairAssessment) -> AssessmentResult:
        """Weighs saved costs again, because answers or safety alerts may have changed since they were saved."""
        data = AssessmentIn(session_id=assessment.session_id, **assessment.inputs)
        return self.evaluate(user, data, assessment.result["currency"])[1]

    @staticmethod
    def _decide(
        feasibility: str, reasons: list[str], comparison: ComparisonResult, warranty_active: bool
    ) -> tuple[str, list[str]]:
        reasons = list(reasons)
        if feasibility in {"unsafe", "needs_inspection"}:
            return "professional_inspection_required", reasons
        if comparison.leaning == "replacement":
            if comparison.decisive_reason:
                reasons.append(comparison.decisive_reason)
            else:
                against = [factor.finding for factor in comparison.factors if factor.leans == "replacement"]
                reasons += against
            if warranty_active:
                reasons.append("Your warranty is active, so ask about a free repair or exchange before you buy.")
            return "replacement_may_be_more_economical", reasons
        if comparison.leaning == "insufficient":
            if feasibility == "self_service":
                reasons.append("Try the free steps before you spend any money.")
                return "repair_recommended", reasons
            if warranty_active:
                reasons.append("Your warranty is active, so ask the maker to repair it before you pay for anything.")
                return "repair_recommended", reasons
            reasons.append(
                "The costs are not known yet. Get a written quote, "
                "then enter it here with the price of a comparable device."
            )
            return "professional_inspection_required", reasons
        reasons += [factor.finding for factor in comparison.factors if factor.leans == "repair"]
        if comparison.leaning == "balanced":
            reasons.append("The two options are close, so FixIt favours the one that keeps the device in use.")
        return "repair_recommended", reasons

    @staticmethod
    def _table(
        currency: str, facts: ComparisonInput, comparison: ComparisonResult, weight: float, parts: str
    ) -> list[ComparisonRow]:
        performance = {
            "yes": "Meets your needs once repaired",
            "partly": "Partly meets your needs once repaired",
            "no": "Does not meet your needs, even repaired",
        }.get(facts.meets_needs, "Same as before the fault")
        rows = [
            ComparisonRow(
                factor="Estimated cost",
                repair=money(facts.repair_cost, currency),
                replacement=money(facts.replacement_cost, currency),
            ),
            ComparisonRow(
                factor="Expected useful life",
                repair=f"{years(facts.years_after_repair)} (estimate)",
                replacement=f"{years(facts.years_new_device)} (estimate)",
            ),
        ]
        if facts.repair_cost is not None and facts.replacement_cost:
            rows.append(
                ComparisonRow(
                    factor="Cost per year of use",
                    repair=money(round(facts.repair_cost / Decimal(str(facts.years_after_repair)), 0), currency),
                    replacement=money(
                        round(facts.replacement_cost / Decimal(str(facts.years_new_device)), 0), currency
                    ),
                )
            )
        return [
            *rows,
            ComparisonRow(
                factor="Parts availability",
                repair={"unknown": "Not checked"}.get(parts, parts.capitalize()),
                replacement="Not applicable",
            ),
            ComparisonRow(factor="Performance", repair=performance, replacement="That of a new device"),
            ComparisonRow(
                factor="Environmental impact",
                repair=f"Keeps about {weight:g} kg of electronics in use for longer",
                replacement="Creates demand for another device",
            ),
        ]

    @staticmethod
    def _uncertainties(data: AssessmentIn, *, years_assumed: bool, note: str) -> list[str]:
        notes = []
        if data.repair_cost is None:
            notes.append("No repair cost has been entered. FixIt does not guess prices.")
        elif data.repair_cost.source == "user_estimate":
            notes.append("The repair cost is your own estimate. Get a written quote before you decide.")
        if data.replacement_cost is None:
            notes.append("No replacement cost has been entered. Look up a comparable device.")
        elif data.replacement_cost.source == "user_estimate":
            notes.append("The replacement cost is your own estimate. Check the current price of a comparable device.")
        if years_assumed:
            notes.append(f"The remaining life after repair is worked out from the device's age. {note}")
        if data.parts_availability == "unknown":
            notes.append("Nobody has checked yet whether parts are available.")
        return notes

    # Storage

    def create(self, user: User, data: AssessmentIn) -> RepairAssessment:
        session, result = self.evaluate(user, data)
        repair = replacement = None
        if data.repair_cost:
            repair = RepairEstimate(
                device_id=session.device_id,
                session_id=session.id,
                amount=data.repair_cost.amount,
                currency=user.currency,
                source=data.repair_cost.source,
            )
        if data.replacement_cost:
            replacement = ReplacementEstimate(
                device_id=session.device_id,
                session_id=session.id,
                amount=data.replacement_cost.amount,
                currency=user.currency,
                source=data.replacement_cost.source,
            )
        self.db.add_all([row for row in (repair, replacement) if row])
        self.db.flush()
        assessment = RepairAssessment(
            user_id=user.id,
            device_id=session.device_id,
            session_id=session.id,
            repair_estimate_id=repair.id if repair else None,
            replacement_estimate_id=replacement.id if replacement else None,
            outcome=result.outcome,
            cost_ratio=result.cost_ratio,
            inputs=_inputs(data),
            result=result.model_dump(mode="json"),
        )
        self.db.add(assessment)
        self.db.flush()
        return assessment

    def get(self, user: User, assessment_id: uuid.UUID) -> RepairAssessment:
        query = select(RepairAssessment).where(
            RepairAssessment.id == assessment_id, RepairAssessment.user_id == user.id
        )
        assessment = self.db.scalar(query)
        if assessment is None:
            raise NotFound("This assessment does not exist. It may have been deleted.")
        return assessment

    def latest(self, user: User, session_id: uuid.UUID) -> RepairAssessment | None:
        return self.db.scalar(
            select(RepairAssessment)
            .where(RepairAssessment.session_id == session_id, RepairAssessment.user_id == user.id)
            .order_by(RepairAssessment.created_at.desc())
            .limit(1)
        )


def _had_accident(session: DiagnosticSession, category: CategoryRules) -> bool:
    for asked in session.questions:
        question = category.questions.get(asked.question_key)
        if question and asked.answer:
            options = (question.options.get(value) for value in asked.answer.values)
            if any(option and option.accident for option in options):
                return True
    return False


def _inputs(data: AssessmentIn) -> dict[str, Any]:
    return data.model_dump(mode="json", exclude={"session_id"})


def to_out(assessment: RepairAssessment) -> AssessmentOut:
    return AssessmentOut(
        id=assessment.id,
        created_at=assessment.created_at,
        session_id=assessment.session_id,
        device_id=assessment.device_id,
        inputs=assessment.inputs,
        result=AssessmentResult.model_validate(assessment.result),
    )
