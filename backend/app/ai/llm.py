"""The interface for an optional language model.

The rest of the app depends on `LanguageModel` only. Without a model,
`get_language_model` returns None and callers use their deterministic path.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

from app.core.config import get_settings

SchemaT = TypeVar("SchemaT", bound=BaseModel)
Effort = Literal["low", "medium", "high"]


class LLMError(Exception):
    """The model gave no usable answer. Callers fall back to rules."""


class LanguageModel(Protocol):
    provider: str
    model: str
    # True if text leaves this computer. Such a model may only suggest a problem, and only if the user agreed.
    online: bool

    def structured(
        self, *, system: str, content: str | list[dict[str, Any]], schema: type[SchemaT], effort: Effort = "low"
    ) -> SchemaT: ...

    def text(self, *, system: str, content: str, effort: Effort = "low") -> str: ...


def get_language_model() -> LanguageModel | None:
    """Gemini, if the server has a key for it. Otherwise FixIt works with its rules alone."""
    settings = get_settings()
    if settings.gemini_api_key is None:
        return None
    from app.ai.gemini import GeminiModel

    return GeminiModel(settings.gemini_api_key.get_secret_value().strip(), settings.gemini_model)
