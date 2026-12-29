"""Runs a written scenario through the real engines, without a database or a web server."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.diagnostic_rules.loader import UNSURE, CategoryRules, get_categories, load_yaml
from app.services.safety.engine import NONE_VALUE, SafetyEngine
from app.services.troubleshooting.engine import DiagnosticEngine, FaultState
from app.services.troubleshooting.extraction import answers_from_device, extract_with_rules

DATASETS = Path(__file__).resolve().parents[1] / "datasets"


@dataclass
class Run:
    problem: str | None
    asked: list[str] = field(default_factory=list)
    stopped_by: list[str] = field(default_factory=list)
    states: list[FaultState] = field(default_factory=list)

    @property
    def leading(self) -> FaultState | None:
        return self.states[0] if self.states else None


def load_scenarios(name: str) -> list[dict[str, Any]]:
    scenarios = load_yaml(DATASETS / "scenarios" / f"{name}.yaml")["scenarios"]
    questions = get_categories()[name].questions
    for scenario in scenarios:
        for key, value in scenario["answers"].items():
            if value != UNSURE and value not in questions[key].options:
                raise ValueError(f"Scenario {scenario['id']}: '{value}' is not an answer to {key}")
    return scenarios


def run(category: CategoryRules, safety: SafetyEngine, scenario: dict[str, Any]) -> Run:
    """Follows the order the app uses: safety on the text, then on the screen, then on every answer."""
    text = scenario["description"]
    extraction = extract_with_rules(category, text)
    result = Run(problem=extraction.problem_key)
    hits = safety.check_text(text) or safety.check_answer(safety.rules.screen.key, scenario.get("screen", [NONE_VALUE]))
    if hits:
        result.stopped_by = [hit.condition.key for hit in hits]
        return result
    if result.problem is None and "problem" in scenario["expect"]:
        # The app shows the closest matches and the full list, and the user picks one.
        result.asked.append("select_problem")
        result.problem = scenario["expect"]["problem"][0]
    problem = category.problems.get(result.problem or "")
    if problem is None:
        return result

    early = {**answers_from_device(category, scenario.get("specifications", {})), **extraction.answers}
    answers = {key: [early[key].value] for key in problem.questions if key in early}
    engine = DiagnosticEngine(category)
    while True:
        for key, values in answers.items():
            if hits := safety.check_answer(key, values):
                result.stopped_by = [hit.condition.key for hit in hits]
                return result
        upcoming = engine.next_question(problem, answers)
        if upcoming is None:
            break
        key = upcoming.question.key
        result.asked.append(key)
        answers[key] = [scenario["answers"].get(key, UNSURE)]
    result.states = engine.assess(problem, answers, finished=True)
    return result


def failures(scenario: dict[str, Any], result: Run) -> list[str]:
    """What differs from the scenario's expectations. An empty list means it passed."""
    expect = scenario["expect"]
    if "safety" in expect:
        missed = [key for key in expect["safety"] if key not in result.stopped_by]
        return [f"the safety engine missed {key}" for key in missed]
    if result.stopped_by:
        return [f"stopped for {', '.join(result.stopped_by)}, but nothing dangerous was described"]
    if result.problem not in expect["problem"]:
        return [f"recognised the problem as {result.problem}"]
    problems = []
    leading = result.leading
    if leading is None or leading.fault.key not in expect["leading"]:
        problems.append(f"the leading fault is {leading.fault.key if leading else 'missing'}")
    elif leading.status not in expect["status"]:
        problems.append(f"{leading.fault.key} is {leading.status}")
    wrong = [
        state.fault.key
        for state in result.states
        if state.fault.key in expect.get("not_supported", ())
        and state.status in {"supported", "professional_inspection"}
    ]
    return problems + [f"{key} should not be supported" for key in wrong]
