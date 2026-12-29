"""Loads and validates the rule files for each device category.

Adding a category means adding a folder under app/diagnostic_rules with four
files. No Python changes are needed.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

RULES_DIR = Path(__file__).resolve().parent
UNSURE = "unsure"

Direction = Literal["supports", "weakens", "rules_out"]


class _Loader(yaml.SafeLoader):
    """Reads yes, no, on and off as text. Plain YAML would turn them into booleans."""


_Loader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return yaml.load(handle, Loader=_Loader)  # noqa: S506 - subclass of SafeLoader


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SpecField(Strict):
    key: str
    label: str
    type: Literal["text", "integer", "choice"]
    unit: str | None = None
    placeholder: str | None = None
    options: list[str] = []
    min: int | None = None
    max: int | None = None


class UsageProfile(Strict):
    key: str
    label: str


class Planning(Strict):
    weight_kg: float
    service_life_years: float
    new_device_life_years: float
    note: str


class ImageView(Strict):
    key: str
    label: str
    guidance: str
    damage: list[str]


class ClipPrompts(Strict):
    damaged: list[str] = Field(min_length=1)
    intact: list[str] = Field(min_length=1)


class DamageClass(Strict):
    key: str
    label: str
    look_for: str
    consequences: str
    next_action: str
    uncertainty: str
    faults: list[str]
    clip: ClipPrompts | None = None


class Fault(Strict):
    key: str
    name: str
    # Where the fault sits in the interface's drawing of the device. Faults outside the device have none.
    part: str | None = None
    confirm: Literal["user", "technician"]
    cost: Literal["free", "part", "service"]
    repair: str
    self_checks: list[str] = []
    ask_technician: list[str] = []


class Option(Strict):
    value: str
    label: str
    because: str
    supports_strong: list[str] = []
    supports: list[str] = []
    weakens_strong: list[str] = []
    weakens: list[str] = []
    rules_out: list[str] = []
    accident: bool = False  # Many warranties exclude accidental damage.

    @cached_property
    def effects(self) -> dict[str, tuple[Direction, int]]:
        table: dict[str, tuple[Direction, int]] = {}
        groups: list[tuple[list[str], Direction, int]] = [
            (self.supports_strong, "supports", 2),
            (self.supports, "supports", 1),
            (self.weakens_strong, "weakens", 2),
            (self.weakens, "weakens", 1),
            (self.rules_out, "rules_out", 2),
        ]
        for faults, direction, strength in groups:
            for fault in faults:
                if fault in table:
                    raise ValueError(f"option '{self.value}' lists fault '{fault}' twice")
                table[fault] = (direction, strength)
        return table


class SpecPrefill(Strict):
    key: str
    values: dict[str, str] = {}
    ranges: list[tuple[float | None, str]] = []

    def match(self, raw: str) -> str | None:
        if self.values:
            return self.values.get(raw)
        try:
            number = float(raw)
        except ValueError:
            return None
        for limit, value in self.ranges:
            if limit is None or number <= limit:
                return value
        return None


class Prefill(Strict):
    spec: SpecPrefill | None = None
    text: dict[str, list[str]] = {}


class Question(Strict):
    key: str
    topic: str
    text: str
    help: str | None = None
    reason: str | None = None  # Why it is asked. Without one, the causes it separates are named.
    kind: Literal["single", "multiple"] = "single"
    effort: Literal[1, 2, 3] = 1
    unsure_label: str = "Not sure"
    allow_unsure: bool = True
    options: dict[str, Option]
    prefill: Prefill = Prefill()

    def max_effect(self, fault_key: str) -> int:
        return max((opt.effects[fault_key][1] for opt in self.options.values() if fault_key in opt.effects), default=0)

    def choices(self) -> list[dict[str, str]]:
        listed = [{"value": opt.value, "label": opt.label} for opt in self.options.values()]
        return [*listed, {"value": UNSURE, "label": self.unsure_label}] if self.allow_unsure else listed


class ProblemDefinition(Strict):
    key: str
    group: str
    title: str
    patterns: list[str]
    faults: list[str] = Field(min_length=1)
    questions: list[str] = Field(min_length=1)

    @cached_property
    def compiled(self) -> list[re.Pattern[str]]:
        return [re.compile(pattern) for pattern in self.patterns]


class CategoryRules(Strict):
    slug: str
    name: str
    plural: str
    specifications: list[SpecField]
    usage_profiles: list[UsageProfile]
    planning: Planning
    image_views: list[ImageView]
    damage_classes: list[DamageClass]
    faults: dict[str, Fault]
    questions: dict[str, Question]
    groups: dict[str, str]
    problems: dict[str, ProblemDefinition]

    @model_validator(mode="after")
    def references_exist(self) -> CategoryRules:
        errors: list[str] = []

        def check(kind: str, names: list[str], known: Any, where: str) -> None:
            errors.extend(f"{where}: unknown {kind} '{name}'" for name in names if name not in known)

        damage = {item.key for item in self.damage_classes}
        for view in self.image_views:
            check("damage class", view.damage, damage, f"image view {view.key}")
        for item in self.damage_classes:
            check("fault", item.faults, self.faults, f"damage class {item.key}")
        for question in self.questions.values():
            for option in question.options.values():
                check("fault", list(option.effects), self.faults, f"question {question.key}.{option.value}")
            check("option", list(question.prefill.text), question.options, f"question {question.key} prefill")
            if question.prefill.spec:
                spec = question.prefill.spec
                check("specification", [spec.key], {s.key for s in self.specifications}, f"question {question.key}")
                targets = [*spec.values.values(), *(value for _, value in spec.ranges)]
                check("option", targets, question.options, f"question {question.key} prefill")
            for patterns in question.prefill.text.values():
                for pattern in patterns:
                    re.compile(pattern)
        for problem in self.problems.values():
            where = f"problem {problem.key}"
            check("group", [problem.group], self.groups, where)
            check("fault", problem.faults, self.faults, where)
            check("question", problem.questions, self.questions, where)
            if errors:
                continue
            for fault in problem.faults:
                if not any(self.questions[key].max_effect(fault) for key in problem.questions):
                    errors.append(f"{where}: no question can give evidence about '{fault}'")
            _ = problem.compiled
        if errors:
            raise ValueError(f"Rule files for '{self.slug}' are inconsistent:\n- " + "\n- ".join(errors))
        return self

    def view(self, key: str) -> ImageView | None:
        return next((view for view in self.image_views if view.key == key), None)

    def damage_class(self, key: str) -> DamageClass | None:
        return next((item for item in self.damage_classes if item.key == key), None)


def rule_version(definition: dict[str, Any]) -> str:
    canonical = json.dumps(definition, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def load_category(folder: Path) -> CategoryRules:
    base = load_yaml(folder / "category.yaml")
    faults = load_yaml(folder / "faults.yaml")["faults"]
    questions = load_yaml(folder / "questions.yaml")["questions"]
    problems = load_yaml(folder / "problems.yaml")
    return CategoryRules(
        **base,
        faults={key: {"key": key, **body} for key, body in faults.items()},
        questions={
            key: {
                "key": key,
                **body,
                "options": {value: {"value": value, **option} for value, option in body["options"].items()},
            }
            for key, body in questions.items()
        },
        groups=problems["groups"],
        problems={key: {"key": key, **body} for key, body in problems["problems"].items()},
    )


def load_categories(root: Path = RULES_DIR) -> dict[str, CategoryRules]:
    folders = sorted(path.parent for path in root.glob("*/category.yaml"))
    categories = [load_category(folder) for folder in folders]
    return {category.slug: category for category in categories}


@lru_cache
def get_categories() -> dict[str, CategoryRules]:
    return load_categories()
