"""Measures a vision provider on labelled photos that you supply.

Run from the backend folder, with its virtual environment active:

    python ../ml/evaluation/evaluate_images.py --data ../ml/datasets/images

The folder needs the photos and a labels.csv:

    file,view,damage
    0001.jpg,screen,cracked_screen
    0002.jpg,screen,
    0003.jpg,charging_port,port_damage|corrosion

Leave `damage` empty for an intact part. Include plenty of those: a model that
sees damage everywhere looks good on damaged photos alone. A damage type is
scored only on photos whose view FixIt checks for it.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

ENOUGH = 30  # fewer damaged or intact photos than this say little about a damage type


@dataclass
class Score:
    found: int = 0
    missed: int = 0
    false_alarms: int = 0
    correctly_clear: int = 0

    @property
    def precision(self) -> float | None:
        reported = self.found + self.false_alarms
        return self.found / reported if reported else None

    @property
    def recall(self) -> float | None:
        present = self.found + self.missed
        return self.found / present if present else None

    @property
    def enough(self) -> bool:
        return self.found + self.missed >= ENOUGH and self.false_alarms + self.correctly_clear >= ENOUGH


def score(rows: Iterable[tuple[set[str], set[str], set[str]]]) -> dict[str, Score]:
    """Each row is (damage in the photo, damage reported, damage types checked for this view)."""
    scores: dict[str, Score] = {}
    for present, reported, checked in rows:
        for key in checked:
            item = scores.setdefault(key, Score())
            if key in present and key in reported:
                item.found += 1
            elif key in present:
                item.missed += 1
            elif key in reported:
                item.false_alarms += 1
            else:
                item.correctly_clear += 1
    return dict(sorted(scores.items()))


def read_labels(folder: Path, views: dict[str, set[str]]) -> list[tuple[Path, str, set[str]]]:
    known = set().union(*views.values())
    rows = []
    with (folder / "labels.csv").open(encoding="utf-8-sig", newline="") as handle:
        for number, row in enumerate(csv.DictReader(handle), start=2):
            damage = {item.strip() for item in (row["damage"] or "").split("|") if item.strip()}
            path = folder / row["file"].strip()
            view = row["view"].strip()
            if view not in views:
                raise ValueError(f"labels.csv line {number}: unknown view {view!r}. Use one of {sorted(views)}")
            if unknown := damage - known:
                raise ValueError(f"labels.csv line {number}: unknown damage {sorted(unknown)}. Use {sorted(known)}")
            if not path.is_file():
                raise ValueError(f"labels.csv line {number}: {path.name} does not exist")
            rows.append((path, view, damage))
    return rows


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure a vision provider on labelled photos.")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--category", default="laptop")
    parser.add_argument("--provider", choices=["auto", "clip"], default="auto")
    parser.add_argument("--threshold", type=float, help="CLIP threshold to try, between 0.5 and 1")
    parser.add_argument("--out", type=Path, help="also write the result as JSON")
    arguments = parser.parse_args()

    from app.core.config import get_settings
    from app.diagnostic_rules.loader import get_categories
    from app.services.vision.base import VisionError
    from app.services.vision.preprocess import prepare
    from app.services.vision.registry import build_vision_provider

    changes: dict[str, object] = {"vision_provider": arguments.provider}
    if arguments.threshold:
        changes["clip_threshold"] = arguments.threshold
    provider = build_vision_provider(get_settings().model_copy(update=changes))
    if provider is None:
        sys.exit("No vision provider is available. Run: python -m app.cli fetch-clip")
    category = get_categories()[arguments.category]
    views = {view.key: set(view.damage) for view in category.image_views}
    labels = read_labels(arguments.data, views)

    rows, failed = [], []
    for path, view_key, present in labels:
        view = category.view(view_key)
        assert view is not None
        candidates = [damage for key in view.damage if (damage := category.damage_class(key))]
        try:
            output = provider.analyse(
                prepare(path.read_bytes()), device_name=category.name, view=view, candidates=candidates
            )
        except VisionError as exc:
            failed.append(f"{path.name}: {exc}")
            continue
        rows.append((present, {item.damage_class for item in output.findings}, views[view_key]))

    scores = score(rows)
    print(f"{provider.provider}, {provider.model}: {len(rows)} photos scored, {len(failed)} failed\n")
    print(f"{'damage type':24}{'present':>9}{'found':>7}{'false alarms':>14}{'recall':>8}{'precision':>11}")
    for key, item in scores.items():
        note = "" if item.enough else "  too few photos to judge"
        print(
            f"{key:24}{item.found + item.missed:>9}{item.found:>7}{item.false_alarms:>14}"
            f"{_percent(item.recall):>8}{_percent(item.precision):>11}{note}"
        )
    intact = [reported for present, reported, _ in rows if not present]
    if intact:
        print(f"\nIntact photos with at least one false alarm: {sum(map(bool, intact))} of {len(intact)}")
    for line in failed:
        print(f"failed: {line}")
    print("\nThese figures describe this photo set only. They are not a claim about other photos.")
    if arguments.out:
        result = {
            "provider": provider.provider,
            "model": provider.model,
            "threshold": arguments.threshold,
            "photos": len(rows),
            "failed": failed,
            "scores": {key: {**asdict(i), "recall": i.recall, "precision": i.precision} for key, i in scores.items()},
            "measured_at": datetime.now(UTC).isoformat(),
        }
        arguments.out.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
