"""The evaluation scripts must count correctly, or their figures mean nothing."""

import pytest
from evaluate_images import Score, read_labels, score


def test_scores_count_hits_misses_and_false_alarms():
    checked = {"crack", "dent"}
    rows = [
        ({"crack"}, {"crack"}, checked),
        ({"crack"}, set(), checked),
        (set(), {"crack", "dent"}, checked),
        (set(), set(), checked),
        ({"crack"}, {"crack"}, {"dent"}),  # this view is not checked for cracks
    ]
    result = score(rows)
    assert result["crack"] == Score(found=1, missed=1, false_alarms=1, correctly_clear=1)
    assert (result["crack"].recall, result["crack"].precision) == (0.5, 0.5)
    assert result["dent"].recall is None and result["dent"].precision == 0
    assert not result["crack"].enough


def test_labels_are_checked_before_anything_is_measured(tmp_path):
    views = {"screen": {"crack"}}
    (tmp_path / "a.jpg").write_bytes(b"x")

    def labels(line: str):
        (tmp_path / "labels.csv").write_text(f"file,view,damage\n{line}\n", encoding="utf-8")
        return read_labels(tmp_path, views)

    assert labels("a.jpg,screen,crack") == [(tmp_path / "a.jpg", "screen", {"crack"})]
    assert labels("a.jpg,screen,")[0][2] == set()
    for line, message in (
        ("a.jpg,roof,", "unknown view"),
        ("a.jpg,screen,rust", "unknown damage"),
        ("b.jpg,screen,", "does not exist"),
    ):
        with pytest.raises(ValueError, match=message):
            labels(line)
