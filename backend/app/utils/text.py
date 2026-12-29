"""Text helpers shared by the safety engine and the symptom extractor."""

import re

_CONTRACTIONS = [
    (re.compile(r"\bwon'?t\b"), "will not"),
    (re.compile(r"\bcan(?:'t|not)\b|\bcant\b"), "can not"),
    (re.compile(r"\b(do|does|did|is|are|was|were|has|have|had|would|could|should)n'?t\b"), r"\1 not"),
    (re.compile(r"\bain'?t\b"), "is not"),
]
_CLAUSE_BREAK = re.compile(r"[.!?;\n]+(?:\s+|$)|\n+")


def normalise(text: str) -> str:
    """Lower-case, straighten quotes and spell out negatives, so one pattern covers every form."""
    result = text.lower().replace("\u2019", "'").replace("\u2018", "'").replace("wi fi", "wi-fi")
    for pattern, replacement in _CONTRACTIONS:
        result = pattern.sub(replacement, result)
    return re.sub(r"\s+", " ", result).strip()


def sentences(text: str) -> list[tuple[str, str]]:
    """Split into (original, normalised) sentences, so quotes can use the user's own words."""
    parts = (part.strip() for part in _CLAUSE_BREAK.split(text))
    return [(part, normalise(part)) for part in parts if part]


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def list_faults(names: list[str]) -> str:
    """Fault names can contain "or", so semicolons keep them apart."""
    return "; ".join(lower_first(name) for name in names)


def join_names(names: list[str], conjunction: str = "and") -> str:
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} {conjunction} {names[-1]}"
