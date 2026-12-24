from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app import crud
from app.dependencies import SessionDep, SettingsDep
from app.schemas import TokenResponse
from app.services.auth import create_token, password_hash

router = APIRouter(tags=["auth"])


@router.post("/token", summary="Получить JWT")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep,
          settings: SettingsDep) -> TokenResponse:
    user = crud.get_user_by_name(session, form.username)
    if user is None or not password_hash.verify(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль",
                            headers={"WWW-Authenticate": "Bearer"})
    return TokenResponse(access_token=create_token(user.id, settings))
