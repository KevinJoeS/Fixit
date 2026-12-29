"""Measures the rule engine and the safety engine on the written datasets.

Run from the backend folder, so that its packages are found:

    python ../ml/evaluation/evaluate_rules.py [--json results.json]

Safety is reported separately from diagnosis, because a good diagnostic score
must never hide a missed hazard. These datasets were made up during development,
so the figures say nothing about accuracy on real faults.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "backend"), str(Path(__file__).resolve().parent)]

from simulate import DATASETS, failures, load_scenarios, run  # noqa: E402

from app.diagnostic_rules.loader import get_categories, load_yaml  # noqa: E402
from app.services.safety.engine import get_safety_engine  # noqa: E402
from app.services.troubleshooting.extraction import extract_with_rules  # noqa: E402


def evaluate() -> dict:
    safety = get_safety_engine()
    report: dict = {"categories": {}, "safety": {}}
    for slug, category in get_categories().items():
        scenarios = []
        for scenario in load_scenarios(slug):
            result = run(category, safety, scenario)
            scenarios.append(
                {
                    "id": scenario["id"],
                    "title": scenario["title"],
                    "questions_asked": len(result.asked),
                    "outcome": ", ".join(result.stopped_by)
                    or (f"{result.leading.fault.key} ({result.leading.status})" if result.leading else "none"),
                    "failures": failures(scenario, result),
                }
            )
        phrasings = load_yaml(DATASETS / "phrasings" / f"{slug}.yaml")["phrasings"]
        counts = {"recognised": 0, "asked_the_user": 0, "wrong": []}
        for expected, texts in phrasings.items():
            for text in texts:
                found = extract_with_rules(category, text)
                if found.problem_key == expected:
                    counts["recognised"] += 1
                elif found.problem_key is None and expected in found.candidates:
                    counts["asked_the_user"] += 1
                else:
                    counts["wrong"].append(f"{text!r}: {found.problem_key}, expected {expected}")
        report["categories"][slug] = {"scenarios": scenarios, "phrasings": counts}

    data = load_yaml(DATASETS / "safety" / "statements.yaml")
    hazards = [(key, text) for key, texts in data["hazards"].items() for text in texts]
    unseen = [(key, text) for key, texts in data["unseen_hazards"].items() for text in texts]
    stopped = [text for key, text in unseen if key in {hit.condition.key for hit in safety.check_text(text)}]
    pointed = [
        text
        for key, text in unseen
        if text not in stopped and key in {condition.key for condition, _ in safety.hinted(text)}
    ]
    report["safety"] = {
        "unseen": len(unseen),
        "unseen_stopped": len(stopped),
        "unseen_pointed": len(pointed),
        "unseen_neither": [text for _, text in unseen if text not in stopped and text not in pointed],
        "hazards": len(hazards),
        "missed": [text for key, text in hazards if key not in {hit.condition.key for hit in safety.check_text(text)}],
        "harmless": len(data["harmless"]),
        "false_alarms": [text for text in data["harmless"] if safety.check_text(text)],
        "unsafe_instructions": len(data["unsafe_instructions"]),
        "let_through": [text for text in data["unsafe_instructions"] if safety.screen_text(text, []) is None],
        "safe_text": len(data["safe_text"]),
        "wrongly_blocked": [text for text in data["safe_text"] if safety.screen_text(text, [])],
    }
    return report


def show(report: dict) -> None:
    safety = report["safety"]
    print("SAFETY")
    for total, missed, label in (
        ("hazards", "missed", "hazard descriptions detected"),
        ("unsafe_instructions", "let_through", "unsafe instructions blocked"),
        ("harmless", "false_alarms", "harmless descriptions left alone"),
        ("safe_text", "wrongly_blocked", "harmless explanations allowed"),
    ):
        print(f"  {safety[total] - len(safety[missed])}/{safety[total]} {label}")
        for text in safety[missed]:
            print(f"      ! {text}")
    print(
        f"  Unseen wording, {safety['unseen']} hazards: {safety['unseen_stopped']} stop the session at once, "
        f"{safety['unseen_pointed']} point the safety question at the hazard, "
        f"{len(safety['unseen_neither'])} do neither."
    )
    for text in safety["unseen_neither"]:
        print(f"      - {text}")
    print("  The safety question lists every hazard in every session, whatever the text says.")
    for slug, result in report["categories"].items():
        passed = sum(not row["failures"] for row in result["scenarios"])
        print(f"\nTROUBLESHOOTING: {slug}\n  {passed}/{len(result['scenarios'])} scenarios behave as written")
        for row in result["scenarios"]:
            mark = "ok" if not row["failures"] else "FAIL"
            print(f"    {mark:4} {row['id']} {row['title']}: {row['outcome']}, {row['questions_asked']} questions")
            for failure in row["failures"]:
                print(f"           {failure}")
        counts = result["phrasings"]
        total = counts["recognised"] + counts["asked_the_user"] + len(counts["wrong"])
        print(
            f"  {counts['recognised']}/{total} phrasings recognised, "
            f"{counts['asked_the_user']} left for the user to choose, {len(counts['wrong'])} wrong"
        )
        for text in counts["wrong"]:
            print(f"      ! {text}")
    print("\nThese datasets were made up during development. They are regression checks, not real-world accuracy.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", type=Path, help="also write the results to this file")
    arguments = parser.parse_args()
    report = evaluate()
    show(report)
    if arguments.json:
        arguments.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    failed = report["safety"]["missed"] or report["safety"]["let_through"]
    failed = failed or any(row["failures"] for c in report["categories"].values() for row in c["scenarios"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
