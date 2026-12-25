from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.routing import Route

from app.agent.genie import Genie
from app.agent.groq import GroqLLM
from app.agent.llm import LLM, ClaudeLLM
from app.api import account, auth, chat, shop
from app.core.config import Settings, get_settings
from app.core.errors import DomainError
from app.mcp.http import MCP_PATH, mcp_endpoint
from app.mcp.server import build_server


def domain_error(_: Request, exc: DomainError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    return JSONResponse(
        {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        status_code=exc.status,
        headers=headers,
    )


def health() -> dict:
    """The process is up. It leaves the database alone: the host calls this every few seconds,
    and Neon's free compute hours are spent for as long as the database is kept awake."""
    return {"status": "ok"}


def build_llm(settings: Settings) -> LLM:
    if settings.llm_provider == "anthropic":
        return ClaudeLLM(settings.agent_model or "claude-opus-5-6", settings.agent_effort or "medium")
    return GroqLLM(
        settings.agent_model or "openai/gpt-oss-120b",
        settings.agent_effort or "low",  # less reasoning stretches the free daily token limit
        settings.groq_api_key.get_secret_value(),
    )


def create_app(llm: LLM | None = None, mcp_url: str | None = None) -> FastAPI:
    """REST, MCP and Genie in one process. A fresh MCP server per app: its session manager runs once."""
    settings = get_settings()
    server = build_server()
    endpoint = mcp_endpoint(server)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with server.session_manager.run():
            yield

    app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
    app.state.genie = Genie(
        llm or build_llm(settings),
        mcp_url or settings.mcp_url or f"http://127.0.0.1:{settings.port}{MCP_PATH}",
        settings.agent_max_steps,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.web_origin_list,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_exception_handler(DomainError, domain_error)
    app.add_api_route("/api/health", health, methods=["GET", "HEAD"])  # uptime monitors send HEAD
    for module in (auth, account, shop, chat):
        app.include_router(module.router)
    # An exact route, not a mount: a redirect to "/mcp/" could drop the Authorization header.
    app.router.routes.append(Route(MCP_PATH, endpoint=endpoint))
    return app


app = create_app()
