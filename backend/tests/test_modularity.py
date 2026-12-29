"""A second device category must need rule files only, and no Python."""

import re
import shutil

import pytest

from app.core.config import PROJECT_DIR
from app.diagnostic_rules import loader
from app.diagnostic_rules.loader import RULES_DIR, load_categories
from app.services.safety.rule_check import check_rule_text
from app.services.troubleshooting.rule_store import sync_rules
from tests.support import Api

GUIDE = PROJECT_DIR / "docs" / "architecture" / "new-device-category.md"
# The example in the guide is the test case, so the guide cannot go out of date.
PRINTER = dict(
    re.findall(r"^## (\w+\.yaml)\n.*?^```yaml\n(.*?)^```", GUIDE.read_text("utf-8"), re.MULTILINE | re.DOTALL)
)


@pytest.fixture
def two_categories(tmp_path, monkeypatch, db, safety):
    shutil.copytree(RULES_DIR / "laptop", tmp_path / "laptop")
    (tmp_path / "printer").mkdir()
    for name, content in PRINTER.items():
        (tmp_path / "printer" / name).write_text(content, encoding="utf-8")
    categories = load_categories(tmp_path)
    check_rule_text(categories, safety)
    loader.get_categories.cache_clear()
    monkeypatch.setattr(loader, "RULES_DIR", tmp_path)
    monkeypatch.setattr(loader.load_categories, "__defaults__", (tmp_path,))
    sync_rules(db, categories, safety)
    db.commit()
    yield categories
    loader.get_categories.cache_clear()


def test_a_new_category_works_from_registration_to_the_report(two_categories, api: Api):
    assert [item["slug"] for item in api.get("/device-categories")] == ["laptop", "printer"]
    body = {
        "category": "printer", "brand": "Epson", "model": "L3250", "purchase_year": 2024,
        "condition": "good", "warranty_status": "none", "specifications": {"technology": "Inkjet"},
    }  # fmt: skip
    device = api.post("/devices", body, expect=201)
    session = api.run(api.start(device["id"], "It does not print"), {"jam_light": "no", "ink_level": "no"})
    assert [(item["key"], item["status"]) for item in session["faults"]] == [
        ("empty_ink", "supported"),
        ("paper_path", "less_likely"),
    ]
    report = api.post("/reports/generate", {"session_id": session["id"]}, expect=201)
    assert report["snapshot"]["device"]["category_name"] == "Printer"
    # The safety rules apply to every category.
    assert api.start(device["id"], "There is smoke coming out")["status"] == "safety_stopped"


@pytest.mark.parametrize(
    ("name", "old", "new", "message"),
    [
        ("problems.yaml", "[paper_path, empty_ink]", "[paper_path, ghost]", "unknown fault 'ghost'"),
        ("questions.yaml", "rules_out: [empty_ink]", "rules_out: [ghost]", "unknown fault 'ghost'"),
        ("problems.yaml", "[jam_light, ink_level]", "[jam_light, ghost]", "unknown question 'ghost'"),
        ("faults.yaml", "confirm: user", "confirm: maybe", "confirm"),
        ("faults.yaml", "cost: free", "cost: free\n    probability: 0.8", "probability"),
    ],
)
def test_broken_rule_files_are_refused_with_a_clear_message(tmp_path, name, old, new, message):
    (tmp_path / "printer").mkdir()
    for file, content in PRINTER.items():
        text = content.replace(old, new, 1) if file == name else content
        (tmp_path / "printer" / file).write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_categories(tmp_path)
