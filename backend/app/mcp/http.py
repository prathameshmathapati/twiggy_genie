"""Streamable HTTP endpoint with per-request bearer authentication.

The server is stateless: there is no MCP session for one user to inherit from another, and
every request is authenticated on its own.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings
from app.db.base import unit_of_work
from app.domain import accounts

MCP_PATH = "/mcp"


def _user_for(token: str) -> int | None:
    with unit_of_work() as db:
        return accounts.authenticate_token(db, token)


class BearerAuth:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        scheme, _, token = header.partition(" ")
        user_id = None
        if scheme.lower() == "bearer" and token.strip():
            user_id = await run_in_threadpool(_user_for, token.strip())
        if user_id is None:
            response = JSONResponse(
                {"error": {"code": "UNAUTHENTICATED", "message": "Send a valid 'Authorization: Bearer <token>'."}},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        scope["state"] = {**scope.get("state", {}), "user_id": user_id}
        await self.app(scope, receive, send)


def _transport_security() -> TransportSecuritySettings:
    """Only known Host and Origin values are served (DNS rebinding protection)."""
    settings = get_settings()
    hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    origins = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
    for host in settings.public_host_list:
        hosts += [host, f"{host}:*"]
        origins += [f"https://{host}"]
    return TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins)


def mcp_endpoint(server: MCPServer) -> ASGIApp:
    app = server.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        transport_security=_transport_security(),
    )
    return BearerAuth(app)
