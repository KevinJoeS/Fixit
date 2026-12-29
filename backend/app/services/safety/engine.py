"""The safety engine.

It depends only on its own rule file. It never calls the language model or the
diagnostic engine, so neither can change its decisions. Every recommendation
passes through `guard_steps`. Generated explanations pass through `screen_text`,
and generated descriptions of a photo or a symptom through `screen_observation`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Literal

from app.diagnostic_rules.loader import RULES_DIR, Option, Question, Strict, load_yaml
from app.utils.text import join_names, normalise, sentences

NONE_VALUE = "none"

# Words that may sit between a negative and a hazard, as in "no smoke, sparks or burning smell".
# "But" is not one of them: in "never dropped but got wet", the hazard is real.
_FILLER = (
    r"(?:\W+(?:any|a|an|the|sign|signs|of|or|and|nor|is|are|was|were|been|has|have|had|get|gets|got|getting|even|really|"
    r"visible|strange|smoke|smoking|sparks?|smells?|odou?r|burning|burnt|swelling|swollen|bulging|bulge|liquids?|"
    r"spills?|heat|water|damage|melted|melting|shocks?|dropped)){0,8}\W*$"
)
_NEGATED = re.compile(
    rf"(?:\b(?:no|without|never|nor|neither|zero)\b{_FILLER}"
    rf"|\b(?:do|did|does|have|has|can|could) not\W+"
    rf"(?:see|seen|notice|noticed|smell|smelled|feel|felt|hear|have|had){_FILLER}"
    rf"|\b(?:is|are|was|were|has|have) not(?:\W+(?:been|even|really|at all))?\W*$"
    rf"|\bnot{_FILLER})"
)
_DIRECT_NEGATION = re.compile(r"\b(?:do not|don't|never)\b(?:\W+\w+){0,6}\W*$", re.IGNORECASE)


class Condition(Strict):
    key: str
    title: str
    screen_label: str
    message: str
    actions: list[str]
    hint: str
    patterns: list[str]
    image_findings: list[str] = []
    answers: dict[str, list[str]] = {}

    @cached_property
    def compiled(self) -> list[re.Pattern[str]]:
        return [re.compile(pattern) for pattern in self.patterns]


class Screen(Strict):
    key: str
    topic: str
    text: str
    help: str
    none_label: str


class Caution(Strict):
    title: str
    message: str
    actions: list[str]


class SafetyRules(Strict):
    screen: Screen
    conditions: list[Condition]
    caution: Caution
    general_advice: str
    prohibited: list[str]
    not_observable: list[str]


@dataclass(frozen=True)
class SafetyHit:
    condition: Condition
    severity: Literal["critical", "caution"]
    source: Literal["description", "message", "answer", "image"]
    trigger: str


@dataclass(frozen=True)
class GuardedSteps:
    allowed: bool
    steps: list[str]
    removed: list[str]


class SafetyEngine:
    def __init__(self, rules: SafetyRules):
        self.rules = rules
        self.conditions = {condition.key: condition for condition in rules.conditions}
        self._prohibited = [re.compile(pattern, re.IGNORECASE) for pattern in rules.prohibited]
        self._not_observable = [re.compile(pattern, re.IGNORECASE) for pattern in rules.not_observable]

    @cached_property
    def screen_question(self) -> Question:
        """The first question of every session, for every device category."""
        screen = self.rules.screen
        options = {
            condition.key: Option(value=condition.key, label=condition.screen_label, because=condition.title)
            for condition in self.rules.conditions
        }
        options[NONE_VALUE] = Option(
            value=NONE_VALUE, label=screen.none_label, because="No dangerous condition was reported."
        )
        return Question(
            key=screen.key,
            topic=screen.topic,
            text=screen.text,
            help=screen.help,
            kind="multiple",
            allow_unsure=False,
            options=options,
        )

    def screen_reason(self, text: str) -> str:
        """Why the safety question is asked, pointing at the dangers the user's own words brush against."""
        hinted = self.hinted(text)
        if not hinted:
            return "Safety comes first. The answer decides whether it is safe to go on."
        words = join_names([f"\u201c{word}\u201d" for word in dict.fromkeys(word for _, word in hinted[:3])])
        labels = join_names([f"\u201c{condition.screen_label}\u201d" for condition, _ in hinted[:3]], "or")
        return f"You wrote {words}, so check closely for {labels}."

    # Detection

    def hinted(self, text: str) -> list[tuple[Condition, str]]:
        """Dangers that a word in the text brushes against, with that word. They stop nothing by themselves."""
        normal = normalise(text)
        found = ((condition, re.search(condition.hint, normal)) for condition in self.rules.conditions)
        return [(condition, match.group(0)) for condition, match in found if match]

    def check_text(self, text: str, source: Literal["description", "message"] = "description") -> list[SafetyHit]:
        hits: dict[str, SafetyHit] = {}
        for original, normal in sentences(text):
            for condition in self.rules.conditions:
                if condition.key in hits:
                    continue
                for pattern in condition.compiled:
                    if any(not _NEGATED.search(normal[: match.start()]) for match in pattern.finditer(normal)):
                        hits[condition.key] = SafetyHit(condition, "critical", source, original)
                        break
        return list(hits.values())

    def check_answer(self, question_key: str, values: Iterable[str]) -> list[SafetyHit]:
        chosen = set(values)
        hits = []
        for condition in self.rules.conditions:
            reported = question_key == self.rules.screen.key and condition.key in chosen
            if reported or chosen & set(condition.answers.get(question_key, [])):
                hits.append(SafetyHit(condition, "critical", "answer", condition.screen_label))
        return hits

    def check_image_findings(self, findings: Iterable[tuple[str, str]]) -> list[SafetyHit]:
        """Takes (damage class, certainty). Clear findings stop the session; possible ones ask the user to look."""
        hits = []
        for damage_class, certainty in findings:
            for condition in self.rules.conditions:
                if damage_class not in condition.image_findings:
                    continue
                if certainty == "visible":
                    hits.append(SafetyHit(condition, "critical", "image", damage_class))
                else:
                    hits.append(SafetyHit(self._as_caution(condition), "caution", "image", damage_class))
        return hits

    def _as_caution(self, condition: Condition) -> Condition:
        words = self.rules.caution.model_dump() | {"title": f"{self.rules.caution.title} {condition.title.lower()}"}
        return condition.model_copy(update=words)

    # Enforcement

    def guard_steps(self, steps: Iterable[str], active_conditions: Iterable[str]) -> GuardedSteps:
        """Runs before any recommendation is shown."""
        active = [self.conditions[key] for key in dict.fromkeys(active_conditions) if key in self.conditions]
        steps = list(steps)
        if active:
            actions = dict.fromkeys(action for condition in active for action in condition.actions)
            return GuardedSteps(allowed=False, steps=list(actions), removed=steps)
        safe = [step for step in steps if not self.prohibited_in(step, allow_negated=True)]
        return GuardedSteps(allowed=True, steps=safe, removed=[step for step in steps if step not in safe])

    def screen_text(self, text: str, active_conditions: Iterable[str]) -> str | None:
        """Returns why generated text must not be shown, or None if it may be."""
        if list(active_conditions):
            return "a critical safety alert is open"
        found = self.prohibited_in(text)
        return f"it contained a prohibited instruction: {found!r}" if found else None

    def screen_observation(self, text: str) -> str | None:
        """Like `screen_text`, for generated text about what a photo or a description shows."""
        for pattern in self._not_observable:
            if match := pattern.search(text):
                return f"it claimed something that cannot be observed: {match.group(0)!r}"
        return self.screen_text(text, [])

    def prohibited_in(self, text: str, *, allow_negated: bool = False) -> str | None:
        """Generated text gets no benefit of the doubt. Reviewed rule text may say 'do not open the case'."""
        for pattern in self._prohibited:
            for match in pattern.finditer(text):
                if allow_negated and _DIRECT_NEGATION.search(text[: match.start()]):
                    continue
                return match.group(0)
        return None


def load_safety_engine(path: Path = RULES_DIR / "common" / "safety.yaml") -> SafetyEngine:
    return SafetyEngine(SafetyRules(**load_yaml(path)))


@lru_cache
def get_safety_engine() -> SafetyEngine:
    return load_safety_engine()
