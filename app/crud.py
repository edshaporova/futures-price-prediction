"""Запросы к базе данных."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Prediction, User


def get_user_by_name(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(User.username == username))


def add_prediction(session: Session, result: dict) -> Prediction:
    prediction = Prediction(**result)
    session.add(prediction)
    session.commit()
    return prediction


def list_predictions(session: Session, limit: int, offset: int, signal: str | None) -> list[Prediction]:
    query = select(Prediction)
    if signal is not None:
        query = query.where(Prediction.signal == signal)
    return list(session.scalars(query.order_by(Prediction.id).limit(limit).offset(offset)))


def delete_prediction(session: Session, prediction_id: int) -> bool:
    prediction = session.get(Prediction, prediction_id)
    if prediction is None:
        return False
    session.delete(prediction)
    session.commit()
    return True
