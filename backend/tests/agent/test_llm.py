"""The real SDK against a canned API: what we send, and what we keep from the answer."""

import json

import anthropic
import anyio
import httpx2
import pytest

from app.agent.llm import ClaudeLLM


def _sse(model: str) -> bytes:
    usage = {"input_tokens": 1000, "output_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 2000}
    start = {"id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [],
             "stop_reason": None, "stop_sequence": None, "usage": usage}
    events = [
        {"type": "message_start", "message": start},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "sig"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "Looking."}},
        {"type": "content_block_stop", "index": 1},
        {"type": "content_block_start", "index": 2,
         "content_block": {"type": "tool_use", "id": "toolu_1", "name": "view_cart", "input": {}}},
        {"type": "content_block_delta", "index": 2, "delta": {"type": "input_json_delta", "partial_json": "{}"}},
        {"type": "content_block_stop", "index": 2},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None},
         "usage": {"output_tokens": 100}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


@pytest.mark.parametrize(
    "model, has_fallback, cost",
    [("claude-opus-5-6", True, 0.0064), ("claude-haiku-5-5", False, 0.00017)],
)
def test_request_and_reply(model, has_fallback, cost):
    sent = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.update(body=json.loads(request.content), beta=request.headers.get("anthropic-beta", ""))
        return httpx2.Response(200, content=_sse(model), headers={"content-type": "text/event-stream"})

    client = anthropic.AsyncAnthropic(
        api_key="test-only", http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    )
    text = []

    async def on_text(delta):
        text.append(delta)

    async def run():
        llm = ClaudeLLM(model, "medium", client)
        return await llm.respond("sys", [], [{"role": "user", "content": "hi"}], on_text)

    reply = anyio.run(run)
    body = sent["body"]
    assert (body["model"], body["stream"], body["output_config"]) == (model, True, {"effort": "medium"})
    assert body["cache_control"] == {"type": "ephemeral"}
    assert "thinking" not in body and "temperature" not in body
    assert (body.get("fallbacks") == "default") is has_fallback
    assert ("server-side-fallback" in sent["beta"]) is has_fallback

    assert "".join(text) == "Looking." and reply.stop_reason == "tool_use"
    assert [b["type"] for b in reply.content] == ["thinking", "text", "tool_use"]
    assert reply.content[0]["signature"] == "sig"  # thinking blocks go back unchanged
    assert reply.usage.cost_usd == pytest.approx(cost)
