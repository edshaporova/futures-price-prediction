"""Подключение к базе данных и таблицы SQLAlchemy."""
from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, String, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ticker: Mapped[str] = mapped_column(String(10))
    candle_begin: Mapped[datetime]
    probability_up: Mapped[float]
    direction: Mapped[str] = mapped_column(String(4))
    signal: Mapped[str] = mapped_column(String(5))


@lru_cache
def get_session_factory() -> sessionmaker:
    return sessionmaker(create_engine(get_settings().database_url, pool_pre_ping=True))
