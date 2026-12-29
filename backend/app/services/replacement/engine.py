"""Repair against replacement: a transparent comparison.

The cost ratio is measured against a limit, and every other factor moves that
limit: up when it speaks for repair, down when it speaks for replacement. So the
ratio never decides on its own, and every factor is shown to the user.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

Leaning = Literal["repair", "replacement", "neutral", "unknown"]

# With nothing else known, a repair is worth considering up to half the price of a
# comparable device. This start, the steps and the ceiling are FixIt's own rule of
# thumb, not measured values.
BASE_LIMIT = 50
STEP = 10
HIGHEST_LIMIT = 70
# This close to the limit, neither option is clearly better.
MARGIN = 5
# Costs per year of use count as equal when they are within this share of each other,
# and as far apart when a year with the repaired device costs this much more.
YEARLY_COST_TOLERANCE = 0.15
YEARLY_COST_FAR = 1.5

NOT_ENOUGH = "Even when repaired, it does not do what you need."


@dataclass(frozen=True)
class ComparisonInput:
    repair_cost: Decimal | None
    replacement_cost: Decimal | None
    device_age_years: float
    service_life_years: float
    years_after_repair: float
    years_new_device: float
    parts_availability: str
    warranty_active: bool | None  # None when the user does not know
    accidental_damage: bool
    meets_needs: str
    reliability: str


@dataclass(frozen=True)
class Factor:
    key: str
    label: str
    finding: str
    leans: Leaning
    weight: int


@dataclass(frozen=True)
class ComparisonResult:
    leaning: Literal["repair", "replacement", "balanced", "insufficient"]
    ratio: float | None
    limit: int
    factors: list[Factor]
    decisive_reason: str | None = None


def years(value: float) -> str:
    number = f"{value:g}"
    return f"{number} year" if number == "1" else f"{number} years"


def cost_ratio(repair: Decimal, replacement: Decimal) -> float:
    """Repair Cost Ratio = (estimated repair cost / comparable replacement cost) x 100."""
    return round(float(repair / replacement * 100), 1)


class ReplacementEngine:
    def compare(self, data: ComparisonInput) -> ComparisonResult:
        ratio = None
        if data.repair_cost is not None and data.replacement_cost:
            ratio = cost_ratio(data.repair_cost, data.replacement_cost)
        others = self._others(data)
        limit = self._limit(others)
        factors = [self._ratio(ratio, limit, self.switch_point(data)), *others]
        if reason := self._settled(data):
            return ComparisonResult("replacement", ratio, limit, factors, reason)
        if ratio is None:
            return ComparisonResult("insufficient", None, limit, factors)
        if ratio > limit + MARGIN:
            return ComparisonResult("replacement", ratio, limit, factors)
        return ComparisonResult("balanced" if ratio >= limit - MARGIN else "repair", ratio, limit, factors)

    def switch_point(self, data: ComparisonInput) -> tuple[Decimal, float] | None:
        """The repair cost above which repair stops being the better choice, all else being equal.

        This is not simply the limit, because a dearer repair also costs more per year of use,
        and that lowers the limit.
        """
        if not data.replacement_cost or self._settled(data):
            return None
        highest = None
        for percent in range(0, 101):
            amount = (data.replacement_cost * percent / 100).quantize(Decimal("0.01"))
            if percent <= self._limit(self._others(replace(data, repair_cost=amount))) + MARGIN:
                highest = (amount, float(percent))
        return highest

    @staticmethod
    def _settled(data: ComparisonInput) -> str | None:
        """The two answers that decide against a repair at any price."""
        if data.parts_availability == "unavailable":
            return "The parts this repair needs are not available."
        return NOT_ENOUGH if data.meets_needs == "no" else None

    def _others(self, data: ComparisonInput) -> list[Factor]:
        return [
            self._yearly_cost(data),
            self._age(data),
            self._parts(data),
            self._warranty(data),
            self._performance(data),
            self._reliability(data),
        ]

    @staticmethod
    def _limit(others: list[Factor]) -> int:
        steps = sum(factor.weight * {"repair": 1, "replacement": -1}.get(factor.leans, 0) for factor in others)
        return min(HIGHEST_LIMIT, max(0, BASE_LIMIT + STEP * steps))

    @staticmethod
    def _ratio(ratio: float | None, limit: int, switch: tuple[Decimal, float] | None) -> Factor:
        label = "Repair cost ratio"
        if ratio is None:
            return Factor("cost_ratio", label, "Needs a repair cost and a replacement cost.", "unknown", 0)
        text = f"The repair costs {ratio:g}% of a comparable replacement."
        if switch:
            text += f" Weighed with the other factors, a repair makes sense up to about {switch[1]:g}%."
        distance = abs(ratio - limit)
        if distance <= MARGIN:
            return Factor("cost_ratio", label, text, "neutral", 0)
        return Factor(
            "cost_ratio", label, text, "repair" if ratio < limit else "replacement", 2 if distance > 20 else 1
        )

    @staticmethod
    def _yearly_cost(data: ComparisonInput) -> Factor:
        label = "Cost per year of use"
        if data.repair_cost is None or not data.replacement_cost:
            return Factor("yearly_cost", label, "Needs a repair cost and a replacement cost.", "unknown", 0)
        repair = float(data.repair_cost) / data.years_after_repair
        new = float(data.replacement_cost) / data.years_new_device
        if abs(repair - new) <= YEARLY_COST_TOLERANCE * new:
            return Factor("yearly_cost", label, "Both options cost about the same for each year of use.", "neutral", 0)
        if repair < new:
            return Factor("yearly_cost", label, "Each further year costs less with a repair.", "repair", 1)
        text = "Each year of use costs less with a new device."
        return Factor("yearly_cost", label, text, "replacement", 2 if repair >= YEARLY_COST_FAR * new else 1)

    @staticmethod
    def _age(data: ComparisonInput) -> Factor:
        label = "Device age"
        age, life = years(data.device_age_years), years(data.service_life_years)
        text = f"It is about {age} old, against a planning life of {life}."
        if data.device_age_years <= data.service_life_years / 2:
            return Factor("age", label, text, "repair", 1)
        if data.device_age_years <= data.service_life_years:
            return Factor("age", label, text, "neutral", 0)
        return Factor("age", label, text, "replacement", 1)

    @staticmethod
    def _parts(data: ComparisonInput) -> Factor:
        table: dict[str, tuple[str, Leaning, int]] = {
            "available": ("The parts are available.", "repair", 1),
            "limited": ("The parts are hard to find.", "replacement", 1),
            "unavailable": ("The parts are not available.", "replacement", 2),
        }
        text, leans, weight = table.get(
            data.parts_availability, ("Nobody has checked yet whether parts are available.", "unknown", 0)
        )
        return Factor("parts", "Parts availability", text, leans, weight)

    @staticmethod
    def _warranty(data: ComparisonInput) -> Factor:
        label = "Warranty"
        if data.warranty_active is None:
            return Factor("warranty", label, "The warranty status is unknown.", "unknown", 0)
        if not data.warranty_active:
            return Factor("warranty", label, "There is no active warranty.", "neutral", 0)
        if data.accidental_damage:
            text = "The warranty is active, but many warranties exclude accidental damage."
            return Factor("warranty", label, text, "repair", 1)
        return Factor("warranty", label, "The warranty is active and may cover this repair.", "repair", 2)

    @staticmethod
    def _performance(data: ComparisonInput) -> Factor:
        table: dict[str, tuple[str, Leaning, int]] = {
            "yes": ("Once repaired, it does everything you need.", "repair", 1),
            "partly": ("Once repaired, it only partly does what you need.", "replacement", 1),
            "no": (NOT_ENOUGH, "replacement", 2),
        }
        text, leans, weight = table.get(
            data.meets_needs, ("You have not said whether a repaired device would meet your needs.", "unknown", 0)
        )
        return Factor("performance", "Performance", text, leans, weight)

    @staticmethod
    def _reliability(data: ComparisonInput) -> Factor:
        table: dict[str, tuple[str, Leaning, int]] = {
            "none": ("It had no other faults.", "repair", 1),
            "some": ("It had other faults before this one.", "replacement", 1),
            "serious": ("It fails often.", "replacement", 2),
        }
        text, leans, weight = table.get(
            data.reliability, ("You have not said how reliable it was before.", "unknown", 0)
        )
        return Factor("reliability", "Reliability", text, leans, weight)
