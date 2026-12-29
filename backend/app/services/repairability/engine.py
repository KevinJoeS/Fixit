"""Can this device reasonably be repaired, and is the evidence good enough to say so?

This looks only at technical evidence and safety. Money is the replacement
engine's job.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.utils.text import list_faults

Feasibility = Literal["unsafe", "needs_inspection", "self_service", "repairable"]


@dataclass(frozen=True)
class FaultFact:
    name: str
    status: str
    cost: str  # free, part or service
    repair: str
    # False for separate damage that a photo shows. It needs a repair, but it explains nothing.
    explains_problem: bool = True


@dataclass(frozen=True)
class RepairabilityInput:
    faults: Sequence[FaultFact]
    critical_alerts: Sequence[str]
    # Damage from photos that the user has not confirmed.
    unconfirmed_damage: Sequence[str]
    has_technician_quote: bool
    warranty_active: bool


@dataclass(frozen=True)
class RepairabilityResult:
    feasibility: Feasibility
    reasons: list[str]


def _names(faults: Sequence[FaultFact]) -> str:
    return list_faults([fault.name for fault in faults])


class RepairabilityEngine:
    def assess(self, data: RepairabilityInput) -> RepairabilityResult:
        reasons: list[str] = []
        if data.critical_alerts:
            hazards = list_faults(list(data.critical_alerts))
            return RepairabilityResult(
                "unsafe", [f"There is an open safety alert ({hazards}). A professional must look at the device first."]
            )

        causes = [fault for fault in data.faults if fault.explains_problem]
        supported = [fault for fault in causes if fault.status == "supported"]
        internal = [fault for fault in causes if fault.status == "professional_inspection"]
        if separate := [fault for fault in data.faults if not fault.explains_problem]:
            advice = "Check that the quote covers it." if data.has_technician_quote else "Get a quote for that too."
            reasons.append(f"A photo also shows separate damage: {_names(separate)}. {advice}")
        if data.unconfirmed_damage:
            damage = list_faults(list(data.unconfirmed_damage))
            reasons.append(f"A photo may show damage ({damage}). Nobody has confirmed it, so it does not count here.")

        if data.has_technician_quote:
            reasons.insert(0, "A technician has quoted for the repair, so the fault has been looked at in person.")
            return RepairabilityResult("repairable", reasons)
        if internal:
            reasons.insert(0, f"Only an inspection inside can confirm what the evidence points to: {_names(internal)}.")
            if data.warranty_active:
                reasons.append("The warranty is active, so ask the maker's service centre to inspect it first.")
            return RepairabilityResult("needs_inspection", reasons)
        if not supported:
            reasons.insert(0, "The evidence does not point clearly to one fault.")
            if data.warranty_active:
                reasons.append("The warranty is active, so ask the maker's service centre to inspect it first.")
            return RepairabilityResult("needs_inspection", reasons)

        reasons.insert(0, f"The evidence supports: {_names(supported)}.")
        if all(fault.cost == "free" for fault in supported):
            reasons.append("This can usually be fixed with settings, cleaning or software you already have.")
            return RepairabilityResult("self_service", reasons)
        return RepairabilityResult("repairable", reasons)
