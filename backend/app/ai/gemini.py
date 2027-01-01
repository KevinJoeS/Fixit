"""Google Gemini as an optional online model.

It gets text only, and only for a check whose user agreed to it. The key comes from
the environment and appears in no log, error message or response.
"""

from __future__ import annotations

import json
import re
from http.client import HTTPException, HTTPSConnection
from typing import Any

from pydantic import ValidationError

from app.ai.llm import Effort, LLMError, SchemaT

HOST = "generativelanguage.googleapis.com"
PATH = "/v1beta/interactions"
API_REVISION = "2026-05-20"
# The user is waiting, and FixIt's own rules can take over at any time.
TIMEOUT_SECONDS = 12
# Includes the tokens that the model uses to think.
MAX_OUTPUT_TOKENS = 2048

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Phone, account and serial numbers. Error codes such as 0x0000007B are useful and stay.
_LONG_NUMBER = re.compile(r"(?<![\w])\+?\d(?:[ -]?\d){6,}(?!\w)")
_PROBLEMS = {
    400: "the request or the key was refused",
    401: "the key was refused",
    402: "the account has no credit left",
    403: "the key was refused",
    404: "the model does not exist",
    429: "the usage limit is reached",
}


def without_personal_details(text: str) -> str:
    """Removes email addresses and long numbers. It cannot recognise names or addresses."""
    return _LONG_NUMBER.sub("[number removed]", _EMAIL.sub("[email removed]", text))


class GeminiModel:
    provider = "Google Gemini"
    online = True

    def __init__(self, api_key: str, model: str):
        self.model = model
        self._api_key = api_key

    def structured(self, *, system: str, content: str, schema: type[SchemaT], effort: Effort = "low") -> SchemaT:
        reply = self._ask(
            system,
            content,
            effort,
            {"type": "text", "mime_type": "application/json", "schema": schema.model_json_schema()},
        )
        try:
            return schema.model_validate_json(reply)
        except ValidationError as exc:
            raise LLMError("the answer did not have the expected form") from exc

    def text(self, *, system: str, content: str, effort: Effort = "low") -> str:
        return self._ask(system, content, effort)

    def _ask(self, system: str, content: str, effort: Effort, response_format: dict[str, Any] | None = None) -> str:
        body: dict[str, Any] = {
            "model": self.model,
            "system_instruction": system,
            "input": without_personal_details(content),
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": effort},
            # Google keeps no copy for later requests. Its terms for the free tier still apply.
            "store": False,
        }
        if response_format:
            body["response_format"] = response_format
        status, reply = self._send(body)
        if status != 200:
            raise LLMError(f"Gemini: {_PROBLEMS.get(status, 'the service is not available')} (HTTP {status})")
        return _text_of(reply)

    def _send(self, body: dict[str, Any]) -> tuple[int, bytes]:
        # http.client follows no redirects, so the key goes to this host only.
        connection = HTTPSConnection(HOST, timeout=TIMEOUT_SECONDS)
        headers = {"Content-Type": "application/json", "Api-Revision": API_REVISION, "x-goog-api-key": self._api_key}
        try:
            connection.request("POST", PATH, json.dumps(body).encode(), headers)
            response = connection.getresponse()
            return response.status, response.read()
        except (OSError, HTTPException, ValueError) as exc:
            # Only the kind of error: a malformed key would be quoted in the message.
            raise LLMError(f"Gemini could not be reached ({type(exc).__name__})") from None
        finally:
            connection.close()


def _text_of(reply: bytes) -> str:
    try:
        data = json.loads(reply)
        if data.get("status") != "completed":
            raise LLMError("Gemini gave no complete answer")
        parts = [
            part["text"]
            for step in data["steps"]
            if step["type"] == "model_output"
            for part in step["content"]
            if part["type"] == "text"
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise LLMError("Gemini answered in an unexpected form") from exc
    text = "".join(parts).strip()
    if not text:
        raise LLMError("Gemini gave an empty answer")
    return text
