"""The model behind Genie, behind one small interface so tests can script it."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import anthropic

TextSink = Callable[[str], Awaitable[None]]


class ModelError(Exception):
    """A failed model call, with a message that is safe to show the user."""

# US dollars per million tokens: input, 5-minute cache write, cache read, output.
# From the Claude pricing page, December 2026. Haiku 5.5 is its price for prompts up to 100K tokens.
PRICES = {
    "claude-opus-5-6": (4.0, 5.0, 0.20, 20.0),
    "claude-sonnet-5-6": (2.0, 2.5, 0.10, 10.0),
    "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50),
    "claude-opus-4-8": (5.0, 6.25, 0.50, 25.0),
    # Groq list prices (nothing is charged on its free plan). Cached input is counted at full price.
    "openai/gpt-oss-120b": (0.33, 0.33, 0.33, 0.71),
    "openai/gpt-oss-20b": (0.17, 0.17, 0.17, 0.36),
}
# Models with server-side refusal fallbacks. Haiku 5.5 has none.
_HAS_FALLBACK = ("claude-opus-5-6", "claude-sonnet-5-6")


@dataclass
class Usage:
    input_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def add(self, other: "Usage") -> None:
        for name in self.__dataclass_fields__:
            setattr(self, name, getattr(self, name) + getattr(other, name))


def cost(model: str, usage: Usage) -> float:
    price_in, price_write, price_read, price_out = PRICES.get(model, PRICES["claude-opus-5-6"])
    return (
        usage.input_tokens * price_in
        + usage.cache_write_tokens * price_write
        + usage.cache_read_tokens * price_read
        + usage.output_tokens * price_out
    ) / 1_000_000


@dataclass
class Reply:
    content: list[dict]  # replayed to the model unchanged
    stop_reason: str
    usage: Usage


class LLM(Protocol):
    async def respond(self, system: str, tools: list[dict], messages: list[dict], on_text: TextSink) -> Reply: ...


class ClaudeLLM:
    """Streams one model turn. Credentials are resolved by the SDK from the environment."""

    def __init__(self, model: str, effort: str, client: anthropic.AsyncAnthropic | None = None):
        self.model, self.effort, self._client = model, effort, client

    async def respond(self, system: str, tools: list[dict], messages: list[dict], on_text: TextSink) -> Reply:
        if self._client is None:
            self._client = anthropic.AsyncAnthropic()
        request = dict(
            model=self.model,
            max_tokens=16000,
            system=system,
            tools=tools,
            messages=messages,
            cache_control={"type": "ephemeral"},
            output_config={"effort": self.effort},
        )
        if self.model in _HAS_FALLBACK:  # a declined request is retried on a fallback model
            request |= {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        async with self._client.beta.messages.stream(**request) as stream:
            async for text in stream.text_stream:
                await on_text(text)
            message = await stream.get_final_message()

        usage = Usage(
            input_tokens=message.usage.input_tokens,
            cache_write_tokens=message.usage.cache_creation_input_tokens or 0,
            cache_read_tokens=message.usage.cache_read_input_tokens or 0,
            output_tokens=message.usage.output_tokens,
        )
        usage.cost_usd = cost(message.model, usage)
        return Reply([block.to_dict() for block in message.content], message.stop_reason, usage)
