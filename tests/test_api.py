from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import get_settings


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    body = response.json()
    assert body["model"] == "LogisticRegression"
    assert body["horizon_minutes"] == 10


def test_forward_returns_prediction_and_saves_it(client, forward_request):
    response = client.post("/forward", json=forward_request)
    assert response.status_code == 200
    body = response.json()
    # Вероятность для этой свечи посчитана по всему ряду тем же кодом, что в ML.ipynb
    assert body["probability_up"] == pytest.approx(0.534522, abs=1e-5)
    assert body["direction"] == "up"
    assert body["signal"] == "long"
    assert body["candle_begin"] == "2026-08-19T15:30:00"
    assert client.get("/history").json() == [body]


def test_invalid_input(client, forward_request):
    forward_request["candles"][0]["close"] = -1
    assert client.post("/forward", json=forward_request).status_code == 422
    assert client.get("/history").json() == []


def test_not_front_contract(client, forward_request):
    forward_request["ticker"] = "CRZ6"
    response = client.post("/forward", json=forward_request)
    assert response.status_code == 422
    assert "не ближайший контракт" in response.json()["detail"]


def make_token(secret, minutes):
    expires = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": "1", "exp": expires}, secret, algorithm="HS256")


def test_delete_without_valid_token(client, forward_request):
    saved = client.post("/forward", json=forward_request).json()
    secret = get_settings().jwt_secret
    bad_headers = [
        {},
        {"Authorization": "Bearer not_a_token"},
        {"Authorization": f"Bearer {make_token('another_secret_0123456789_0123456789', 5)}"},
        {"Authorization": f"Bearer {make_token(secret, -5)}"},
    ]
    for headers in bad_headers:
        assert client.delete(f"/history/{saved['id']}", headers=headers).status_code == 401
    assert client.get("/history").json() == [saved]


def test_delete_with_token(client, forward_request, auth_headers):
    saved = client.post("/forward", json=forward_request).json()
    assert client.delete(f"/history/{saved['id']}", headers=auth_headers).status_code == 204
    assert client.get("/history").json() == []
    assert client.delete(f"/history/{saved['id']}", headers=auth_headers).status_code == 404


def test_wrong_password(client):
    assert client.post("/token", data={"username": "tester", "password": "wrong"}).status_code == 401


def test_history_pages_and_filter(client, forward_request):
    ids = [client.post("/forward", json=forward_request).json()["id"] for _ in range(5)]
    first = client.get("/history", params={"signal": "long", "limit": 2, "offset": 0}).json()
    second = client.get("/history", params={"signal": "long", "limit": 2, "offset": 2}).json()
    assert [item["id"] for item in first + second] == ids[:4]
    assert client.get("/history", params={"signal": "short"}).json() == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": -1}, {"offset": -1}])
def test_history_wrong_page(client, params):
    assert client.get("/history", params=params).status_code == 422
