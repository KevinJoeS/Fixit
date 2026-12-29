"""E-waste estimates.

A recommendation is only potential. Waste counts as avoided once the user
confirms two facts: the device was repaired, and it is still in use.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

State = Literal["not_assessed", "assessed", "repaired", "kept_in_use", "replaced", "recycled"]


@dataclass(frozen=True)
class DeviceFacts:
    state: State
    weight_kg: float
    weight_is_assumption: bool
    repair_recommended: bool
    additional_years: float | None


@dataclass(frozen=True)
class ImpactTotals:
    assessed: int
    repaired: int
    kept_in_use: int
    replaced: int
    waste_avoided_kg: float
    potential_waste_kg: float
    additional_years: float


NOTES = [
    "All masses are estimates. They count the device's own weight only, and leave out emissions from manufacturing.",
    "Waste counts as avoided only after you confirm both the repair and that the device is still in use.",
    "A repaired device still becomes waste one day. Repair delays that and can replace a purchase.",
]


def basis(weight_kg: float, is_assumption: bool) -> str:
    if is_assumption:
        return (
            f"Based on {weight_kg:g} kg, FixIt's planning assumption for this type of device. "
            "Add the real weight for a better estimate."
        )
    return f"Based on the weight you entered, {weight_kg:g} kg."


def totals(devices: Iterable[DeviceFacts]) -> ImpactTotals:
    devices = list(devices)
    kept = [device for device in devices if device.state == "kept_in_use"]
    potential = [
        device
        for device in devices
        if device.state == "repaired" or (device.state == "assessed" and device.repair_recommended)
    ]
    return ImpactTotals(
        assessed=sum(device.state != "not_assessed" for device in devices),
        repaired=sum(device.state in {"repaired", "kept_in_use"} for device in devices),
        kept_in_use=len(kept),
        replaced=sum(device.state in {"replaced", "recycled"} for device in devices),
        waste_avoided_kg=round(sum(device.weight_kg for device in kept), 2),
        potential_waste_kg=round(sum(device.weight_kg for device in potential), 2),
        additional_years=round(sum(device.additional_years or 0 for device in kept), 1),
    )
