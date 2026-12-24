"""Начальные данные: пользователь из API_USERNAME и API_PASSWORD. Повторный запуск безопасен."""
from app import crud
from app.config import get_settings
from app.database import User, get_session_factory
from app.services.auth import password_hash


def main() -> None:
    settings = get_settings()
    with get_session_factory()() as session:
        user = crud.get_user_by_name(session, settings.api_username)
        if user is None:
            user = User(username=settings.api_username)
            session.add(user)
        user.password_hash = password_hash.hash(settings.api_password)
        session.commit()
    print(f"Пользователь {settings.api_username} готов")


if __name__ == "__main__":
    main()
