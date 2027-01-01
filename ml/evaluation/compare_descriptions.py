"""Compares how well descriptions are recognised with and without the online language model.

Run from the backend folder. The second form needs GEMINI_API_KEY in .env, sends the
made-up descriptions to Google and uses up some of the free requests:

    python ../ml/evaluation/compare_descriptions.py
    python ../ml/evaluation/compare_descriptions.py --online

It measures whether the text is understood, not whether a diagnosis is right.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "backend"), str(Path(__file__).resolve().parent)]

from simulate import DATASETS  # noqa: E402

from app.ai.llm import LLMError, get_language_model  # noqa: E402
from app.diagnostic_rules.loader import get_categories, load_yaml  # noqa: E402
from app.services.troubleshooting.extraction import Extraction, extract_with_rules, suggest_with_model  # noqa: E402

OUTCOMES = ("first", "offered", "wrong", "missed")


def judge(expected: str, found: Extraction) -> str:
    """'first': named first. 'offered': among the choices. 'missed': nothing found."""
    first = found.problem_key or next(iter(found.candidates), None)
    if first is None:
        return "missed"
    if first == expected:
        return "first"
    return "offered" if expected in found.candidates else "wrong"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--online", action="store_true", help="also ask the online model")
    parser.add_argument("--pause", type=float, default=5, help="seconds between requests, for the free usage limit")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    model = get_language_model() if options.online else None
    if options.online and model is None:
        sys.exit("There is no GEMINI_API_KEY in .env.")

    category, failed = get_categories()["laptop"], 0
    for group, problems in load_yaml(DATASETS / "descriptions" / "laptop.yaml").items():
        cases = [(key, text) for key, texts in problems.items() for text in texts]
        rules, online = dict.fromkeys(OUTCOMES, 0), dict.fromkeys(OUTCOMES, 0)
        for expected, text in cases:
            outcome = judge(expected, extract_with_rules(category, text))
            rules[outcome] += 1
            line = f"  rules {outcome:8}"
            if model:
                try:
                    outcome = judge(expected, suggest_with_model(category, text, model))
                    online[outcome] += 1
                except LLMError as error:
                    # Not counted as wrong or right: it says something about the connection, not about the model.
                    outcome, failed = f"failed: {error}", failed + 1
                line += f" with {model.provider} {outcome:8}"
                time.sleep(options.pause)
            print(f"{line} {expected}: {text}")
        print(f"{group}: {len(cases)} descriptions\n  rules: {rules}")
        if model:
            print(f"  with {model.model}: {online}")
    if failed:
        print(f"{failed} requests failed and are not counted.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
