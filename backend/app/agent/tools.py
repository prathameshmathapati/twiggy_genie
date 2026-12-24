"""What the model may call: the MCP tools (except place_order) and two memory tools."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx2
from anyio import to_thread
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.domain import accounts, preferences

# The model never gets this one. Genie's own code calls it, after the user's yes.
WITHHELD = frozenset({"place_order"})

LOCAL_TOOLS = [
    {
        "name": "add_dietary_restriction",
        "description": "Save an allergy or a stricter diet the user mentions that is not already in their "
        "profile. Call it before searching, so the server enforces it. It cannot remove restrictions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "allergens": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "dairy, egg, gluten, peanut, shellfish, soy or tree_nut",
                },
                "diet": {"type": "string", "enum": ["jain", "veg", "eggetarian"]},
            },
        },
    },
    {
        "name": "remember_preference",
        "description": "Remember a lasting taste the user states, such as 'likes very spicy food', for future "
        "chats. Not for one-off wishes, allergies or diet.",
        "input_schema": {
            "type": "object",
            "properties": {"note": {"type": "string"}},
            "required": ["note"],
        },
    },
]


@dataclass
class ToolResult:
    ok: bool
    data: dict  # structured result, or {"error": message}

    def for_model(self) -> str:
        return json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))


def _run_local(user_id: int, name: str, arguments: dict) -> ToolResult:
    try:
        with unit_of_work() as db:
            if name == "remember_preference":
                notes = preferences.remember(db, user_id, str(arguments.get("note", "")))
                return ToolResult(True, {"remembered": [p.note for p in notes]})
            allergens = arguments.get("allergens") or []
            if not isinstance(allergens, list):
                raise DomainError("INVALID_INPUT", "allergens must be a list.", status=422)
            profile = accounts.restrict_profile(db, user_id, allergens, arguments.get("diet"))
            return ToolResult(True, {"diet": profile.diet, "allergens": profile.allergens})
    except DomainError as error:
        return ToolResult(False, {"error": f"{error.code}: {error.message}"})


def _save_stated(user_id: int, allergens: list[str], diet: str | None) -> dict | None:
    with unit_of_work() as db:
        return accounts.add_stated_restrictions(db, user_id, allergens, diet)


class Toolbox:
    def __init__(self, client: Client, definitions: list[dict], user_id: int):
        self._client, self._user_id = client, user_id
        self.definitions = definitions
        self._allowed = {d["name"] for d in definitions}

    async def call(self, name: str, arguments: dict) -> ToolResult:
        """A call requested by the model."""
        if name not in self._allowed:
            return ToolResult(False, {"error": f"The tool {name} is not available to you."})
        if name in {t["name"] for t in LOCAL_TOOLS}:
            return await to_thread.run_sync(_run_local, self._user_id, name, arguments)
        return await self.mcp(name, arguments)

    async def save_stated(self, allergens: list[str], diet: str | None) -> dict | None:
        """What the user's own words add to their profile. The model has no say in it."""
        if not allergens and diet is None:
            return None
        return await to_thread.run_sync(_save_stated, self._user_id, allergens, diet)

    async def mcp(self, name: str, arguments: dict) -> ToolResult:
        result = await self._client.call_tool(name, arguments)
        if result.is_error:
            return ToolResult(False, {"error": result.content[0].text})
        return ToolResult(True, result.structured_content)


@asynccontextmanager
async def open_toolbox(url: str, token: str, user_id: int) -> AsyncIterator[Toolbox]:
    """An MCP session as this user, exactly as an external assistant would open one."""
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=30, trust_env=False) as http:
        async with Client(streamable_http_client(url, http_client=http), mode="auto") as client:
            listed = await client.list_tools()
            definitions = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in listed.tools
                if t.name not in WITHHELD
            ]
            yield Toolbox(client, definitions + LOCAL_TOOLS, user_id)
