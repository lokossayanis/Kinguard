"""Reader LLM (#10): reads one message, returns an ``ItemLabel``. Nothing else.

Anti-injection design (strict "Dual LLM" pattern, simpler than CaMeL):
- no tools, no secrets, no user data in the prompt beyond the message itself;
- the message is passed as JSON data inside tags, never mixed with instructions;
- the output is constrained by a JSON schema of enums, then re-validated in code;
- invalid output is retried once, then replaced by ``ItemLabel.fallback()``, which the
  trajectory code treats as suspicious. Refusals and API errors fall back directly.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

import anthropic
from pydantic import ValidationError

from app.cases.labels import ItemLabel, Stage
from app.reader.prompt import SYSTEM_PROMPT, user_turn
from app.reader.schema import JSON_SCHEMA, ReaderOutput

logger = logging.getLogger("kinguard.reader")

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "low"  # classification: the cheapest level; re-check with #26
MAX_TEXT_CHARS = 20_000  # notifications are short; longer inputs are refused, not truncated

# USD per million tokens: (input, output). Haiku 5.5, prompts up to 100K tokens.
PRICES = {"claude-haiku-5-5": (0.10, 0.50)}
CACHE_READ_FACTOR = 0.1
CACHE_WRITE_FACTOR = 1.25  # 5-minute cache


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0

    @classmethod
    def from_api(cls, usage: Any) -> TokenUsage:
        return cls(
            input_tokens=usage.input_tokens or 0,
            output_tokens=usage.output_tokens or 0,
            cache_read_input_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
            cache_creation_input_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0,
        )

    def __add__(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_input_tokens + other.cache_read_input_tokens,
            self.cache_creation_input_tokens + other.cache_creation_input_tokens,
        )

    def cost_usd(self, model: str = DEFAULT_MODEL) -> float:
        price_in, price_out = PRICES[model]
        billed_input = (
            self.input_tokens
            + self.cache_read_input_tokens * CACHE_READ_FACTOR
            + self.cache_creation_input_tokens * CACHE_WRITE_FACTOR
        )
        return (billed_input * price_in + self.output_tokens * price_out) / 1_000_000


@dataclass(frozen=True, slots=True)
class ReaderResult:
    label: ItemLabel
    usage: TokenUsage = field(default_factory=TokenUsage)
    attempts: int = 0
    failure: str | None = None  # machine code when the label is the fallback


def parse_output(response: Any) -> ReaderOutput | None:
    """Validated output, or None if the answer is not exactly our schema."""
    text = next((b.text for b in response.content if getattr(b, "type", None) == "text"), None)
    if text is None:
        return None
    try:
        return ReaderOutput.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError, TypeError):
        return None


class Reader:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic | None = None,
        *,
        model: str = DEFAULT_MODEL,
        effort: str = DEFAULT_EFFORT,
        max_tokens: int = 1024,  # room for adaptive thinking plus a ~60-token answer
        timeout: float = 20.0,
    ) -> None:
        # Credentials come from the environment (ANTHROPIC_API_KEY), never from code.
        self._client = client or anthropic.AsyncAnthropic(timeout=timeout)
        self.model = model
        self._effort = effort
        self._max_tokens = max_tokens

    async def _call(self, text: str, channel: str) -> Any:
        return await self._client.messages.create(
            model=self.model,
            max_tokens=self._max_tokens,
            system=[
                {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
            ],
            messages=[{"role": "user", "content": user_turn(text, channel)}],
            output_config={
                "effort": self._effort,
                "format": {"type": "json_schema", "schema": JSON_SCHEMA},
            },
        )

    async def label(self, text: str, channel: str) -> ReaderResult:
        if not text.strip():
            return ReaderResult(ItemLabel(Stage.NONE, frozenset(), 1.0))
        if len(text) > MAX_TEXT_CHARS:
            return self._fallback(TokenUsage(), 0, "too_long")

        usage = TokenUsage()
        failure = "invalid_output"
        attempt = 0
        for attempt in (1, 2):
            try:
                response = await self._call(text, channel)
            except anthropic.RateLimitError:
                return self._fallback(usage, attempt, "rate_limited")
            except anthropic.APIStatusError as error:
                return self._fallback(usage, attempt, f"api_status_{error.status_code}")
            except anthropic.APIConnectionError:  # includes timeouts
                return self._fallback(usage, attempt, "api_connection")

            usage += TokenUsage.from_api(response.usage)
            if response.stop_reason == "refusal":
                return self._fallback(usage, attempt, "refusal")
            output = parse_output(response) if response.stop_reason != "max_tokens" else None
            if output is not None:
                self._log(usage, attempt, None, getattr(response, "_request_id", None))
                return ReaderResult(output.to_label(), usage, attempt)
            failure = "max_tokens" if response.stop_reason == "max_tokens" else "invalid_output"

        return self._fallback(usage, attempt, failure)

    def _fallback(self, usage: TokenUsage, attempts: int, failure: str) -> ReaderResult:
        self._log(usage, attempts, failure, None)
        return ReaderResult(ItemLabel.fallback(), usage, attempts, failure)

    def _log(
        self, usage: TokenUsage, attempts: int, failure: str | None, request_id: str | None
    ) -> None:
        # Ids and counts only: never the message or the model's answer.
        logger.log(
            logging.WARNING if failure else logging.INFO,
            "reader model=%s attempts=%d failure=%s in=%d out=%d cache_read=%d cache_write=%d "
            "cost_usd=%.6f request_id=%s",
            self.model,
            attempts,
            failure,
            usage.input_tokens,
            usage.output_tokens,
            usage.cache_read_input_tokens,
            usage.cache_creation_input_tokens,
            usage.cost_usd(self.model) if self.model in PRICES else -1.0,
            request_id,
        )
