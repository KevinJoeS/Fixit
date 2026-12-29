"""The diagnostic engine: statuses, question choice and explanations."""

import random

import pytest

from app.diagnostic_rules.loader import UNSURE
from app.services.troubleshooting.engine import DiagnosticEngine, Evidence, ImageEvidence
from tests.support import CHARGER_ANSWERS

STATUSES = {"possible", "supported", "less_likely", "ruled_out", "unknown", "professional_inspection"}


def evidence(*items: tuple[str, int]) -> list[Evidence]:
    return [Evidence(direction, strength, "A reason.") for direction, strength in items]


@pytest.mark.parametrize(
    ("items", "finished", "expected"),
    [
        ([], False, "possible"),
        ([], True, "unknown"),
        ([("supports", 1)], True, "possible"),
        ([("supports", 1), ("supports", 1)], True, "supported"),
        ([("supports", 1), ("supports", 1), ("weakens", 1)], True, "possible"),
        ([("supports", 2)], True, "supported"),
        ([("supports", 2), ("weakens", 1)], True, "supported"),
        ([("supports", 2), ("weakens", 2)], True, "possible"),
        ([("weakens", 1)], True, "less_likely"),
        ([("supports", 1), ("weakens", 2)], True, "less_likely"),
        ([("supports", 1), ("supports", 1), ("rules_out", 2)], True, "ruled_out"),
        ([("supports", 2), ("rules_out", 2)], True, "possible"),
    ],
)
def test_status_follows_from_the_evidence(laptop, items, finished, expected):
    fault = laptop.faults["charger_fault"]
    assert DiagnosticEngine.status_of(fault, evidence(*items), finished) == expected


def test_faults_inside_the_device_are_never_called_supported(laptop):
    fault = laptop.faults["power_circuit_fault"]
    assert (
        DiagnosticEngine.status_of(fault, evidence(("supports", 2), ("supports", 2)), True) == "professional_inspection"
    )


def test_not_sure_is_never_evidence(laptop):
    engine = DiagnosticEngine(laptop)
    for problem in laptop.problems.values():
        states = engine.assess(problem, {key: [UNSURE] for key in problem.questions}, finished=True)
        assert {state.status for state in states} == {"unknown"}
        assert not any(state.evidence for state in states)


def test_any_answers_give_an_explained_result(laptop):
    """Random users, every problem: the session ends, and each status matches its evidence."""
    engine, chance = DiagnosticEngine(laptop), random.Random(7)  # noqa: S311
    for problem in laptop.problems.values():
        for _ in range(40):
            answers: dict[str, list[str]] = {}
            while (upcoming := engine.next_question(problem, answers)) is not None:
                key = upcoming.question.key
                assert key in problem.questions and key not in answers
                assert upcoming.reason and upcoming.remaining >= 1
                answers[key] = [chance.choice([*upcoming.question.options, UNSURE])]
            for state in engine.assess(problem, answers, finished=True):
                assert state.status in STATUSES
                directions = {item.direction for item in state.evidence}
                if state.status in {"supported", "professional_inspection"}:
                    assert "supports" in directions and state.next_steps
                if state.status in {"less_likely", "ruled_out"}:
                    assert directions & {"weakens", "rules_out"} and not state.next_steps
                if state.status != "ruled_out" and state.fault.confirm == "technician":
                    assert "Only an inspection inside the device can confirm this." in state.uncertainties


def test_the_questions_adapt_to_the_answers(laptop):
    engine, problem = DiagnosticEngine(laptop), laptop.problems["not_charging"]

    def path(user: dict[str, str]) -> list[str]:
        answers: dict[str, list[str]] = {}
        while (upcoming := engine.next_question(problem, answers)) is not None:
            answers[upcoming.question.key] = [user.get(upcoming.question.key, UNSURE)]
        return list(answers)

    bad_charger = path(CHARGER_ANSWERS)
    loose_port = path({"recent_event": "drop", "plug_fit": "loose", "other_charger": "same", "runs_plugged_in": "no"})
    unsure = path({})
    assert {bad_charger[0], loose_port[0], unsure[0]} == {problem.questions[0]}
    assert len({tuple(bad_charger), tuple(loose_port), tuple(unsure)}) == 3
    assert sorted(unsure) == sorted(problem.questions)  # nothing is known, so everything is asked


def test_the_reason_fits_the_question(laptop):
    engine = DiagnosticEngine(laptop)
    for problem in laptop.problems.values():
        first = engine.next_question(problem, {})
        assert first is not None, problem.key
        if first.question.key == "recent_event":
            assert first.reason == "What happened beforehand often narrows down the cause."
        else:
            assert first.reason.startswith(("This checks for", "This helps tell")), (problem.key, first.reason)


def test_questions_stop_when_one_cause_is_clearly_ahead(laptop):
    engine, problem = DiagnosticEngine(laptop), laptop.problems["battery_drain"]
    answers = {"battery_health": ["service"], "battery_jump": ["yes"], "drain_when": ["always"]}
    assert engine.next_question(problem, answers) is None


def crack(number: int = 1, certainty: str = "possible", *, confirmed: bool = False) -> ImageEvidence:
    return ImageEvidence(f"analysis-{number}", "cracked_screen", certainty, confirmed)


def test_separate_damage_in_a_photo_is_listed_after_the_causes(laptop):
    engine, problem = DiagnosticEngine(laptop), laptop.problems["slow_performance"]
    states = engine.assess(problem, {}, [crack(certainty="visible")])
    assert [state.fault.key for state in states if not state.explains_problem] == ["display_panel_fault"]
    assert states[-1].fault.key == "display_panel_fault" and states[-1].status == "supported"
    assert "display_panel_fault" not in {state.fault.key for state in engine.assess(problem, {}, [crack()])}


def test_separate_damage_never_steers_or_ends_the_questions(laptop):
    """A cracked screen does not explain why a laptop will not charge."""
    engine, problem = DiagnosticEngine(laptop), laptop.problems["not_charging"]
    photos = [crack(number, "visible", confirmed=True) for number in range(3)]
    answers: dict[str, list[str]] = {}
    while (upcoming := engine.next_question(problem, answers, photos)) is not None:
        plain = engine.next_question(problem, answers)
        assert (upcoming.question.key, upcoming.reason) == (plain.question.key, plain.reason)
        answers[upcoming.question.key] = [CHARGER_ANSWERS.get(upcoming.question.key, UNSURE)]
    assert engine.next_question(problem, answers) is None and len(answers) > 1
    states = engine.assess(problem, answers, photos, finished=True)
    assert states[0].fault.key == "charger_fault"
    # The answers are about charging, so they are neither for nor against the crack.
    assert [item.question_key for item in states[-1].evidence] == [None] and states[-1].uncertainties == []


def test_more_photos_of_the_same_damage_are_not_more_evidence(laptop):
    engine, problem = DiagnosticEngine(laptop), laptop.problems["flickering"]
    photos = [crack(1), crack(2, confirmed=True), crack(3, "visible")]
    state = next(s for s in engine.assess(problem, {}, photos) if s.fault.key == "display_panel_fault")
    assert state.explains_problem
    assert [(item.analysis_id, item.strength) for item in state.evidence] == [("analysis-2", 2)]


def test_no_result_ever_contains_a_probability(laptop):
    engine = DiagnosticEngine(laptop)
    for problem in laptop.problems.values():
        for state in engine.assess(problem, {}, finished=True):
            assert not hasattr(state, "probability")
            assert not any("%" in text and "chance" in text for text in [*state.uncertainties, *state.next_steps])
