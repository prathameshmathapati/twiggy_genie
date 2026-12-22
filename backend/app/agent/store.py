"""Loading and saving chats."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.prompt import system_prompt
from app.core import clock, security
from app.core.errors import not_found
from app.db.models import Conversation
from app.domain import accounts, orders, preferences


@dataclass
class Chat:
    id: str
    system: str
    messages: list
    state: dict


def open_chat(db: Session, user_id: int, conversation_id: str | None) -> Chat:
    if conversation_id is None:
        row = Conversation(
            id=security.new_id("chat"),
            user_id=user_id,
            system=system_prompt(
                accounts.profile_view(db, user_id),
                preferences.list_notes(db, user_id),
                orders.history(db, user_id, limit=3),
            ),
            messages=[],
            state={},
            created_at=clock.now(),
        )
        db.add(row)
    else:
        row = db.scalar(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
        )
        if row is None:  # also covers another user's chat, without saying so
            raise not_found("CONVERSATION_NOT_FOUND", "No such conversation.")
    return Chat(row.id, row.system, list(row.messages), dict(row.state))


def save_chat(db: Session, chat: Chat) -> None:
    row = db.get(Conversation, chat.id)
    row.messages, row.state = list(chat.messages), dict(chat.state)
