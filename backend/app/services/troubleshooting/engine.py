"""The diagnostic engine: pure functions over the rule files.

It holds no state and calls no model. The same answers always give the same
questions, evidence and statuses. It never produces probabilities.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.diagnostic_rules.loader import UNSURE, CategoryRules, Direction, Fault, ProblemDefinition, Question
from app.utils.text import join_names, list_faults

# Both of the first two mean that the evidence points here, so the stronger evidence leads.
STATUS_ORDER = {
    "supported": 0,
    "professional_inspection": 0,
    "possible": 1,
    "unknown": 2,
    "less_likely": 3,
    "ruled_out": 4,
}
OPEN_STATUSES = {"supported", "professional_inspection", "possible", "unknown"}
# A lead this large, over every other fault, ends the questions early.
DECISIVE_MARGIN = 3

Answers = Mapping[str, Sequence[str]]


@dataclass(frozen=True)
class ImageEvidence:
    """A visible damage finding that the user has not rejected."""

    analysis_id: str
    damage_class: str
    certainty: str  # "visible" or "possible"
    confirmed: bool


@dataclass(frozen=True)
class Evidence:
    direction: Direction
    strength: int
    statement: str
    question_key: str | None = None
    analysis_id: str | None = None
    damage_class: str | None = None


@dataclass
class FaultState:
    fault: Fault
    status: str
    evidence: list[Evidence] = field(default_factory=list)
    uncertainties: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)
    # False for damage that a photo shows but that is no known cause of the reported problem.
    explains_problem: bool = True

    @property
    def net(self) -> int:
        score = 0
        for item in self.evidence:
            score += item.strength if item.direction == "supports" else -item.strength
        return score


@dataclass(frozen=True)
class NextQuestion:
    question: Question
    reason: str
    remaining: int


class DiagnosticEngine:
    def __init__(self, category: CategoryRules):
        self.category = category

    # Evidence

    def evidence_for(
        self, fault: Fault, problem: ProblemDefinition, answers: Answers, images: Sequence[ImageEvidence]
    ) -> list[Evidence]:
        found: list[Evidence] = []
        for key in problem.questions:
            question = self.category.questions[key]
            for value in answers.get(key, ()):
                option = question.options.get(value)
                if option and fault.key in option.effects:
                    direction, strength = option.effects[fault.key]
                    found.append(Evidence(direction, strength, option.because, question_key=key))
        for image in self._clearest(images):
            damage = self.category.damage_class(image.damage_class)
            if damage and fault.key in damage.faults:
                strong = image.confirmed or image.certainty == "visible"
                verb = "shows" if strong else "may show"
                note = " You confirmed it." if image.confirmed else ""
                found.append(
                    Evidence(
                        "supports",
                        2 if strong else 1,
                        f"A photo {verb} this damage: {damage.label.lower()}.{note}",
                        analysis_id=image.analysis_id,
                        damage_class=damage.key,
                    )
                )
        return found

    @staticmethod
    def _clearest(images: Sequence[ImageEvidence]) -> list[ImageEvidence]:
        """Several photos of the same damage are one fact, so only the clearest of them counts."""
        best: dict[str, ImageEvidence] = {}
        for image in images:
            rank = (image.confirmed, image.certainty == "visible")
            known = best.get(image.damage_class)
            if known is None or rank > (known.confirmed, known.certainty == "visible"):
                best[image.damage_class] = image
        return list(best.values())

    @staticmethod
    def status_of(fault: Fault, evidence: Sequence[Evidence], finished: bool) -> str:
        support = sum(item.strength for item in evidence if item.direction == "supports")
        against = sum(item.strength for item in evidence if item.direction != "supports")
        strong_support = any(item.direction == "supports" and item.strength == 2 for item in evidence)
        if any(item.direction == "rules_out" for item in evidence):
            # A direct test outweighs hints. Only strong evidence the other way reopens the question.
            return "possible" if strong_support else "ruled_out"
        if support == against == 0:
            return "unknown" if finished else "possible"
        if against > support:
            return "less_likely"
        # Hints alone need a clear lead. One hint against another settles nothing.
        if support > against and (strong_support or support - against >= 2):
            return "professional_inspection" if fault.confirm == "technician" else "supported"
        return "possible"

    def assess(
        self,
        problem: ProblemDefinition,
        answers: Answers,
        images: Sequence[ImageEvidence] = (),
        *,
        finished: bool = False,
    ) -> list[FaultState]:
        states = []
        for key in self._fault_keys(problem, images):
            fault = self.category.faults[key]
            explains = key in problem.faults
            # The answers are about the reported problem, so they say nothing about separate damage.
            evidence = self.evidence_for(fault, problem, answers if explains else {}, images)
            status = self.status_of(fault, evidence, finished)
            states.append(
                FaultState(
                    fault=fault,
                    status=status,
                    evidence=evidence,
                    uncertainties=self._uncertainties(fault, status, problem if explains else None, answers),
                    next_steps=self._next_steps(fault, status),
                    explains_problem=explains,
                )
            )
        states.sort(key=lambda state: (not state.explains_problem, STATUS_ORDER[state.status], -state.net))
        return states

    def _fault_keys(self, problem: ProblemDefinition, images: Sequence[ImageEvidence]) -> list[str]:
        """The problem's own candidates, plus separate damage that a photo clearly shows."""
        keys = list(problem.faults)
        for image in images:
            damage = self.category.damage_class(image.damage_class)
            strong = image.confirmed or image.certainty == "visible"
            if damage and strong and damage.faults and damage.faults[0] not in keys:
                keys.append(damage.faults[0])
        return keys

    def _uncertainties(
        self, fault: Fault, status: str, problem: ProblemDefinition | None, answers: Answers
    ) -> list[str]:
        if status == "ruled_out":
            return []
        notes = []
        if fault.confirm == "technician":
            notes.append("Only an inspection inside the device can confirm this.")
        open_topics = [
            question.topic
            for question in (self.category.questions[key] for key in (problem.questions if problem else ()))
            if question.max_effect(fault.key) and not self._is_informative(question, answers)
        ]
        if open_topics:
            notes.append(f"Not known: {join_names(open_topics[:3], 'or')}.")
        return notes

    @staticmethod
    def _next_steps(fault: Fault, status: str) -> list[str]:
        if status in {"less_likely", "ruled_out"}:
            return []
        if status == "professional_inspection":
            return [*fault.self_checks, fault.repair]
        if status == "supported" or not fault.self_checks:
            return [*fault.self_checks, fault.repair]
        return list(fault.self_checks)

    # Questions

    @staticmethod
    def _is_informative(question: Question, answers: Answers) -> bool:
        return any(value != UNSURE for value in answers.get(question.key, ()))

    def next_question(
        self, problem: ProblemDefinition, answers: Answers, images: Sequence[ImageEvidence] = ()
    ) -> NextQuestion | None:
        """Chooses the unanswered question that says most about the faults still open, for the least effort."""
        # Separate damage must not steer or end the questions about the reported problem.
        states = [state for state in self.assess(problem, answers, images) if state.explains_problem]
        if self._is_decided(states):
            return None
        open_faults = [state.fault for state in states if state.status in OPEN_STATUSES]
        candidates = []
        for position, key in enumerate(problem.questions):
            if key in answers:
                continue
            question = self.category.questions[key]
            touched = sorted(
                ((question.max_effect(fault.key), fault) for fault in open_faults if question.max_effect(fault.key)),
                key=lambda pair: -pair[0],
            )
            if touched:
                value = sum(strength for strength, _ in touched) / question.effort
                is_opener = position == 0 and not any(k in answers for k in problem.questions)
                candidates.append((not is_opener, -value, position, question, [fault.name for _, fault in touched]))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[:3])
        *_, question, names = candidates[0]
        reason = question.reason or self._reason(names)
        return NextQuestion(question=question, reason=reason, remaining=len(candidates))

    @staticmethod
    def _is_decided(states: Sequence[FaultState]) -> bool:
        if not states or states[0].status != "supported":
            return False
        rivals = [state.net for state in states[1:] if state.status in OPEN_STATUSES]
        lead = states[0].net
        return lead >= DECISIVE_MARGIN and all(lead - rival >= DECISIVE_MARGIN for rival in rivals)

    @staticmethod
    def _reason(names: list[str]) -> str:
        if len(names) == 1:
            return f"This checks for one cause: {list_faults(names)}."
        return f"This helps tell these causes apart: {list_faults(names[:3])}."

    def missing_information(
        self, problem: ProblemDefinition, answers: Answers, faults: Sequence[str] | None = None
    ) -> list[str]:
        """What nobody has answered yet. With faults given, only what could still change those."""
        questions = [self.category.questions[key] for key in problem.questions]
        return [
            question.topic
            for question in questions
            if not self._is_informative(question, answers)
            and (faults is None or any(question.max_effect(fault) for fault in faults))
        ]
