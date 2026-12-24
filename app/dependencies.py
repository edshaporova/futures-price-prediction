"""Зависимости, которые маршруты получают через Depends."""
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import User, get_session_factory
from app.services.auth import read_token
from app.services.predictor import Predictor


def get_session() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


@lru_cache
def get_predictor() -> Predictor:
    return Predictor()


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
PredictorDep = Annotated[Predictor, Depends(get_predictor)]
TokenDep = Annotated[str, Depends(OAuth2PasswordBearer(tokenUrl="token"))]


def get_current_user(token: TokenDep, session: SessionDep, settings: SettingsDep) -> User:
    try:
        user = session.get(User, read_token(token, settings))
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Токен неверный или просрочен",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
