"""Genie on a model hosted by Groq, through its OpenAI-style chat completions API.

The rest of the app stores history as content blocks (text, tool_use, tool_result); this module
translates that to Groq's message shape and back.
"""

import asyncio
import json
import math

import httpx2

from app.agent.llm import ModelError, Reply, TextSink, Usage, cost

URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_OUTPUT_TOKENS = 2048  # counts against the per-minute token limit, so kept small
MAX_WAIT_SECONDS = 65  # longer than this means the daily limit, not the per-minute one
ATTEMPTS = 4
_STOP = {"tool_calls": "tool_use", "stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}


def to_messages(system: str, messages: list[dict]) -> list[dict]:
    out = [{"role": "system", "content": system}]
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            out.append({"role": message["role"], "content": content})
        elif message["role"] == "user":
            out += [
                {"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]}
                for b in content
                if b["type"] == "tool_result"
            ]
        else:
            text = "".join(b["text"] for b in content if b["type"] == "text")
            calls = [
                {
                    "id": b["id"],
                    "type": "function",
                    "function": {"name": b["name"], "arguments": json.dumps(b["input"], ensure_ascii=False)},
                }
                for b in content
                if b["type"] == "tool_use"
            ]
            out.append({"role": "assistant", "content": text} | ({"tool_calls": calls} if calls else {}))
    return out


def to_tools(tools: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]},
        }
        for t in tools
    ]


def _arguments(raw: str) -> dict | None:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


class _BadToolCall(Exception):
    """The model wrote a tool call Groq or we could not parse. Asking again usually works."""


class GroqLLM:
    def __init__(self, model: str, effort: str, api_key: str, client: httpx2.AsyncClient | None = None):
        self.model, self.effort, self._key, self._client = model, effort, api_key, client

    async def respond(self, system: str, tools: list[dict], messages: list[dict], on_text: TextSink) -> Reply:
        if not self._key:
            raise ModelError("Genie has no working model credentials on this server.")
        body = {
            "model": self.model,
            "messages": to_messages(system, messages),
            "tools": to_tools(tools),
            "max_completion_tokens": MAX_OUTPUT_TOKENS,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if "gpt-oss" in self.model:
            body |= {"reasoning_effort": self.effort, "include_reasoning": False}
        if self._client is None:
            self._client = httpx2.AsyncClient(timeout=60)

        said = False

        async def forward(delta: str) -> None:
            nonlocal said
            said = True
            await on_text(delta)

        for attempt in range(1, ATTEMPTS + 1):
            try:
                return await self._once(body, forward)
            except _BadToolCall:
                if said or attempt == ATTEMPTS:
                    raise ModelError("The model made a malformed request. Try rephrasing.") from None
            except httpx2.HTTPStatusError as error:
                await self._wait_or_raise(error.response, attempt)
            except httpx2.HTTPError:
                raise ModelError("Could not reach the model. Try again.") from None
        raise ModelError("The model is busy. Try again in a moment.")

    async def _wait_or_raise(self, response: httpx2.Response, attempt: int) -> None:
        status = response.status_code
        if status in (401, 403):
            raise ModelError("Genie has no working model credentials on this server.")
        if status == 413:
            raise ModelError("This chat is too long for the model's limit. Start a new chat.")
        if status == 429:
            try:
                wait = float(response.headers.get("retry-after", "5"))
            except ValueError:
                wait = 5.0
            if wait > MAX_WAIT_SECONDS:
                raise ModelError("The model's daily limit is used up. Try again later.")
            if attempt < ATTEMPTS:
                await asyncio.sleep(math.ceil(wait))
                return
        elif status >= 500 and attempt < ATTEMPTS:
            await asyncio.sleep(2 * attempt)
            return
        if status == 429 or status >= 500:
            raise ModelError("The model is busy. Try again in a moment.")
        raise ModelError("The model request failed. Try again.")

    async def _once(self, body: dict, on_text: TextSink) -> Reply:
        headers = {"Authorization": f"Bearer {self._key}"}
        text, calls, finish, used = "", {}, None, {}
        async with self._client.stream("POST", URL, json=body, headers=headers) as response:
            if response.status_code != 200:
                if b"tool_use_failed" in await response.aread():
                    raise _BadToolCall
                response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                chunk = json.loads(line[6:])
                if "error" in chunk:
                    if "tool_use_failed" in json.dumps(chunk["error"]):
                        raise _BadToolCall
                    raise ModelError("The model request failed. Try again.")
                used = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage") or used
                for choice in chunk.get("choices") or []:
                    delta = choice.get("delta") or {}
                    if delta.get("content"):
                        text += delta["content"]
                        await on_text(delta["content"])
                    for part in delta.get("tool_calls") or []:
                        call = calls.setdefault(part["index"], {"id": "", "name": "", "arguments": ""})
                        function = part.get("function") or {}
                        call["id"] = part.get("id") or call["id"]
                        call["name"] += function.get("name") or ""
                        call["arguments"] += function.get("arguments") or ""
                    finish = choice.get("finish_reason") or finish
        if finish is None:
            raise ModelError("The model's answer was cut off. Try again.")

        content = [{"type": "text", "text": text}] if text else []
        for call in calls.values():
            arguments = _arguments(call["arguments"])
            if arguments is None and finish == "tool_calls":
                raise _BadToolCall
            content.append({"type": "tool_use", "id": call["id"], "name": call["name"], "input": arguments or {}})

        cached = (used.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        usage = Usage(
            input_tokens=used.get("prompt_tokens", 0) - cached,
            cache_read_tokens=cached,
            output_tokens=used.get("completion_tokens", 0),
        )
        usage.cost_usd = cost(self.model, usage)
        return Reply(content, _STOP.get(finish, "end_turn"), usage)
