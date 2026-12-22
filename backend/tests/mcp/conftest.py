"""A real server on a real port, driven by the MCP SDK's own client."""

import socket
import threading
import time

import anyio
import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.main import create_app


@pytest.fixture(scope="session")
def server_url(database):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "server did not start"
        time.sleep(0.02)
    yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
    server.should_exit = True
    thread.join(timeout=10)


class Agent:
    """An MCP client holding one user's token."""

    def __init__(self, url: str, token: str, mode: str = "auto"):
        self.url, self.token, self.mode = url, token, mode

    def run(self, work):
        """Run `await work(client)` inside one connection."""

        async def main():
            headers = {"Authorization": f"Bearer {self.token}"}
            async with httpx2.AsyncClient(headers=headers, timeout=30) as http:
                async with Client(streamable_http_client(self.url, http_client=http), mode=self.mode) as client:
                    return await work(client)

        return anyio.run(main)

    def call(self, tool: str, **arguments):
        return self.run(lambda client: client.call_tool(tool, arguments))

    def ok(self, tool: str, **arguments) -> dict:
        result = self.call(tool, **arguments)
        assert not result.is_error, result.content[0].text
        return result.structured_content

    def refused(self, tool: str, code: str = "", **arguments) -> str:
        result = self.call(tool, **arguments)
        assert result.is_error, f"{tool} unexpectedly succeeded: {result.structured_content}"
        message = result.content[0].text
        assert code in message, message
        return message


@pytest.fixture
def make_agent(server_url, make_user):
    def make(mode="auto", **profile) -> Agent:
        return Agent(server_url, make_user(**profile).token, mode)

    return make
