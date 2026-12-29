"""Start-up check: every instruction in the rule files must pass the safety engine."""

from app.diagnostic_rules.loader import CategoryRules
from app.services.safety.engine import SafetyEngine


def check_rule_text(categories: dict[str, CategoryRules], safety: SafetyEngine) -> None:
    texts: list[tuple[str, str]] = [
        (f"safety condition {condition.key}", action)
        for condition in safety.rules.conditions
        for action in condition.actions
    ]
    texts += [("safety caution", action) for action in safety.rules.caution.actions]
    for category in categories.values():
        for fault in category.faults.values():
            texts += [(f"{category.slug} fault {fault.key}", text) for text in [fault.repair, *fault.self_checks]]
        for question in category.questions.values():
            texts += [
                (f"{category.slug} question {question.key}", text) for text in [question.text, question.help or ""]
            ]
        for damage in category.damage_classes:
            texts.append((f"{category.slug} damage {damage.key}", damage.next_action))
    problems = [
        f"{where}: {found!r} in {text!r}"
        for where, text in texts
        if (found := safety.prohibited_in(text, allow_negated=True))
    ]
    if problems:
        raise ValueError("Rule files contain prohibited instructions:\n- " + "\n- ".join(problems))
