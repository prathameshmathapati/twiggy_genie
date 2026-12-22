"""The Groq adapter against a canned API: what we send, and what we keep from the answer."""

import json

import anyio
import httpx2
import pytest

from app.agent import groq
from app.agent.llm import ModelError
from app.core.config import Settings
from app.main import build_llm

TOOLS = [{"name": "view_cart", "description": "See the cart", "input_schema": {"type": "object", "properties": {}}}]
HISTORY = [
    {"role": "user", "content": "what is in my cart?"},
    {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "view_cart", "input": {}}]},
    {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "{}", "is_error": False}]},
]


def _stream(*deltas, finish, usage=None):
    chunks = [{"choices": [{"delta": d, "finish_reason": None}]} for d in deltas]
    chunks.append({"choices": [{"delta": {}, "finish_reason": finish}]})
    chunks.append({"choices": [], "usage": usage or {"prompt_tokens": 1000, "completion_tokens": 100}})
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx2.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})


TOOL_CALL = _stream(
    {"content": "Looking."},
    {"tool_calls": [{"index": 0, "id": "c2", "function": {"name": "view_cart", "arguments": ""}}]},
    {"tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]},
    finish="tool_calls",
)


def _ask(*responses, key="test-only"):
    """Run one model turn against these responses, in order."""
    sent, text, queue = [], [], list(responses)

    def handler(request):
        sent.append(json.loads(request.content))
        return queue.pop(0)

    async def on_text(delta):
        text.append(delta)

    async def run():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            llm = groq.GroqLLM("openai/gpt-oss-120b", "low", key, client)
            return await llm.respond("sys", TOOLS, HISTORY, on_text)

    return anyio.run(run), sent, "".join(text)


def test_request_and_reply():
    reply, sent, text = _ask(TOOL_CALL)
    body = sent[0]
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "tool"]
    assert body["messages"][2]["tool_calls"][0]["function"] == {"name": "view_cart", "arguments": "{}"}
    assert body["messages"][3] == {"role": "tool", "tool_call_id": "c1", "content": "{}"}
    assert body["tools"][0]["function"]["parameters"] == TOOLS[0]["input_schema"]
    assert (body["reasoning_effort"], body["include_reasoning"]) == ("low", False)

    assert text == "Looking." and reply.stop_reason == "tool_use"
    assert reply.content[1] == {"type": "tool_use", "id": "c2", "name": "view_cart", "input": {}}
    assert (reply.usage.input_tokens, reply.usage.output_tokens) == (1000, 100)
    assert reply.usage.cost_usd == pytest.approx(0.000401)


def test_waits_out_the_per_minute_limit(monkeypatch):
    waited = []

    async def sleep(seconds):
        waited.append(seconds)

    monkeypatch.setattr(groq.asyncio, "sleep", sleep)
    reply, sent, _ = _ask(httpx2.Response(429, headers={"retry-after": "7.2"}), TOOL_CALL)
    assert waited == [8] and len(sent) == 2 and reply.stop_reason == "tool_use"


@pytest.mark.parametrize(
    "response, message",
    [
        (httpx2.Response(429, headers={"retry-after": "3600"}), "daily limit"),
        (httpx2.Response(401), "credentials"),
        (httpx2.Response(413), "too long"),
    ],
)
def test_failures_explain_themselves(response, message):
    with pytest.raises(ModelError, match=message):
        _ask(response)


def test_no_key():
    with pytest.raises(ModelError, match="credentials"):
        _ask(TOOL_CALL, key="")


def test_retries_a_malformed_tool_call():
    bad = httpx2.Response(400, json={"error": {"code": "tool_use_failed"}})
    reply, sent, _ = _ask(bad, TOOL_CALL)
    assert len(sent) == 2 and reply.stop_reason == "tool_use"


def test_a_call_cut_off_by_length_is_not_reported_as_a_tool_turn():
    cut = _stream({"tool_calls": [{"index": 0, "id": "c3", "function": {"name": "view_cart", "arguments": "{\"a"}}]},
                  finish="length")
    reply, _, _ = _ask(cut)
    assert reply.stop_reason == "max_tokens"


def test_groq_is_the_default_and_claude_is_opt_in():
    default = build_llm(Settings(_env_file=None))
    assert isinstance(default, groq.GroqLLM) and default.model == "openai/gpt-oss-120b"
    claude = build_llm(Settings(_env_file=None, llm_provider="anthropic"))
    assert claude.model == "claude-opus-5-6"
