"""The interface for an optional language model. None is included.

The rest of the app depends on `LanguageModel` only. Without a model,
`get_language_model` returns None and callers use their deterministic path.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

SchemaT = TypeVar("SchemaT", bound=BaseModel)
Effort = Literal["low", "medium", "high"]


class LLMError(Exception):
    """The model gave no usable answer. Callers fall back to rules."""


class LanguageModel(Protocol):
    provider: str
    model: str

    def structured(
        self, *, system: str, content: str | list[dict[str, Any]], schema: type[SchemaT], effort: Effort = "low"
    ) -> SchemaT: ...

    def text(self, *, system: str, content: str, effort: Effort = "low") -> str: ...


def get_language_model() -> LanguageModel | None:
    """FixIt ships without a language model. To add one, return it here."""
    return None
