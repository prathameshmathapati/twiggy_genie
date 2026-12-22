from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import DomainError
from app.db.base import unit_of_work
from app.domain import accounts

_bearer = HTTPBearer(auto_error=False)


def bearer_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> str:
    if credentials is None:
        raise DomainError("UNAUTHENTICATED", "Send an 'Authorization: Bearer <token>' header.", status=401)
    return credentials.credentials


def current_user_id(token: Annotated[str, Depends(bearer_token)]) -> int:
    with unit_of_work() as db:
        user_id = accounts.authenticate_token(db, token)
    if user_id is None:
        raise DomainError("UNAUTHENTICATED", "The token is invalid, expired or revoked.", status=401)
    return user_id


Token = Annotated[str, Depends(bearer_token)]
UserId = Annotated[int, Depends(current_user_id)]
