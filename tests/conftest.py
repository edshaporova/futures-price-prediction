"""Тесты работают на своей базе SQLite в памяти и на своих данных из tests/data."""
import json
import os
from pathlib import Path

os.environ.update(DATABASE_URL="sqlite://", JWT_SECRET="test_secret_for_pytest_only_0123456789",
                  JWT_EXPIRE_MINUTES="5", API_USERNAME="tester", API_PASSWORD="tester_password")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, User
from app.dependencies import get_session
from app.main import app
from app.services.auth import password_hash


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    make_session = sessionmaker(engine)
    with make_session() as session:
        session.add(User(username="tester", password_hash=password_hash.hash("tester_password")))
        session.commit()

    def test_session():
        with make_session() as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def forward_request():
    return json.loads((Path(__file__).parent / "data" / "forward_request.json").read_text())


@pytest.fixture
def auth_headers(client):
    response = client.post("/token", data={"username": "tester", "password": "tester_password"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
