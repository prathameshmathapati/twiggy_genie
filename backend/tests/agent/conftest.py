"""A real server whose model is a script: each test says what the "model" does, step by step."""

import json
import socket
import threading
import time

import httpx2
import pytest
import uvicorn

from app.agent.llm import Reply, Usage
from app.main import create_app


def call(name: str, **arguments) -> dict:
    return {"type": "tool_use", "id": "", "name": name, "input": arguments}


def say(text: str) -> dict:
    return {"type": "text", "text": text}


class ScriptedLLM:
    def __init__(self):
        self.steps, self.seen = [], []

    def script(self, *steps):
        """Each step is one model reply: a block, or a list of blocks."""
        self.steps = [step if isinstance(step, list) else [step] for step in steps]

    async def respond(self, system, tools, messages, on_text):
        self.seen.append({"system": system, "tools": tools, "messages": json.loads(json.dumps(messages))})
        assert self.steps, "the model was asked for more replies than the test scripted"
        blocks = self.steps.pop(0)
        if blocks and callable(blocks[0]):
            return await blocks[0](on_text)
        for number, block in enumerate(blocks):
            if block["type"] == "tool_use":
                block["id"] = f"toolu_{len(self.seen)}_{number}"
            else:
                await on_text(block["text"])
        stop = "tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn"
        return Reply(blocks, stop, Usage(input_tokens=10, output_tokens=5, cost_usd=0.001))


@pytest.fixture(scope="session")
def scripted():
    return ScriptedLLM()


@pytest.fixture
def model(scripted):
    scripted.steps, scripted.seen = [], []
    return scripted


@pytest.fixture(scope="session")
def base_url(database, scripted):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
    app = create_app(llm=scripted, mcp_url=f"{url}/mcp")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "server did not start"
        time.sleep(0.02)
    yield url
    server.should_exit = True
    thread.join(timeout=10)


class Turn(list):
    def of(self, kind: str) -> list[dict]:
        return [event for event in self if event["type"] == kind]

    @property
    def text(self) -> str:
        return "".join(event["text"] for event in self.of("text"))


class Diner:
    def __init__(self, url, user):
        self.url, self.user, self.conversation = url, user, None

    def send(self, message: str, **extra) -> Turn:
        body = {"message": message, "conversation_id": self.conversation} | extra
        response = httpx2.post(f"{self.url}/api/chat", json=body, headers=self.user.headers, timeout=30)
        assert response.status_code == 200, response.text
        turn = Turn(json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: "))
        self.conversation = turn.of("conversation")[0]["conversation_id"]
        return turn


@pytest.fixture
def make_diner(base_url, make_user):
    return lambda **profile: Diner(base_url, make_user(**profile))
