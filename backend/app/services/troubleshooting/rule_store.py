"""Copies the rule files into the diagnostic_rules table, so evidence can point at the exact rule version."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.diagnostic_rules.loader import CategoryRules, rule_version
from app.models import DiagnosticRule
from app.services.safety.engine import SafetyEngine

COMMON = "common"
Identity = tuple[str, str, str]


def _definitions(categories: dict[str, CategoryRules], safety: SafetyEngine) -> dict[Identity, dict[str, Any]]:
    found: dict[Identity, dict[str, Any]] = {
        (COMMON, "safety", item.key): item.model_dump(mode="json") for item in safety.rules.conditions
    }
    found[(COMMON, "question", safety.rules.screen.key)] = safety.screen_question.model_dump(mode="json")
    for category in categories.values():
        for question in category.questions.values():
            found[(category.slug, "question", question.key)] = question.model_dump(mode="json")
        for damage in category.damage_classes:
            found[(category.slug, "damage", damage.key)] = damage.model_dump(mode="json")
        for problem in category.problems.values():
            found[(category.slug, "problem", problem.key)] = problem.model_dump(mode="json")
        for fault in category.faults.values():
            found[(category.slug, "fault", fault.key)] = fault.model_dump(mode="json")
    return found


def sync_rules(db: Session, categories: dict[str, CategoryRules], safety: SafetyEngine) -> int:
    """Adds new rule versions and retires old ones. Old rows stay, because past evidence refers to them."""
    wanted = _definitions(categories, safety)
    versions = {identity: rule_version(definition) for identity, definition in wanted.items()}
    current: set[Identity] = set()
    for row in db.scalars(select(DiagnosticRule)):
        identity = (row.category, row.kind, row.key)
        row.active = versions.get(identity) == row.version
        if row.active:
            current.add(identity)
    added = [identity for identity in wanted if identity not in current]
    db.add_all(
        DiagnosticRule(
            category=c, kind=kind, key=key, version=versions[(c, kind, key)], definition=wanted[(c, kind, key)]
        )
        for c, kind, key in added
    )
    db.flush()
    return len(added)


def active_rule_ids(db: Session, category: str) -> dict[tuple[str, str], uuid.UUID]:
    query = select(DiagnosticRule.kind, DiagnosticRule.key, DiagnosticRule.id).where(
        DiagnosticRule.category.in_([category, COMMON]), DiagnosticRule.active
    )
    return {(kind, key): rule_id for kind, key, rule_id in db.execute(query)}
