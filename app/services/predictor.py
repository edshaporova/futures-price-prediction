"""Прогноз направления цены. Признаки считаются тем же кодом, что и при обучении (src/)."""
import json
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd

from app.schemas import ForwardRequest
from src.data_prep import build_continuous_series, contract_expiry
from src.features import make_features

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "direction_logreg_10m.joblib"
QUARTERS = "HMUZ"


class InputDataError(ValueError):
    """Формат запроса верный, но посчитать признаки по этим данным нельзя."""


def shift_ticker(ticker: str, step: int) -> str:
    """Соседний квартальный контракт: CRZ6 -> CRH7 при step=1, CRZ6 -> CRU6 при step=-1."""
    year, quarter = divmod(int(ticker[3]) * 4 + QUARTERS.index(ticker[2]) + step, 4)
    return f"CR{QUARTERS[quarter]}{year % 10}"


class Predictor:
    def __init__(self, model_path: Path = MODEL_PATH):
        self.model = joblib.load(model_path)
        self.meta = json.loads(model_path.with_suffix(".json").read_text(encoding="utf-8"))

    def predict(self, request: ForwardRequest) -> dict:
        features = self._features(request)
        probability = float(self.model.predict_proba(features[self.meta["features"]])[0, 1])
        thresholds = self.meta["signal_thresholds"]
        if probability > thresholds["long_above"]:
            signal = "long"
        elif probability < thresholds["short_below"]:
            signal = "short"
        else:
            signal = "hold"
        return {
            "ticker": request.ticker,
            "candle_begin": max(candle.begin for candle in request.candles),
            "probability_up": probability,
            "direction": "up" if probability > 0.5 else "down",
            "signal": signal,
        }

    def _features(self, request: ForwardRequest) -> pd.DataFrame:
        """Признаки последней свечи, одна строка."""
        last = max(candle.begin for candle in request.candles)
        self._check_front_contract(request.ticker, last)

        front = pd.DataFrame([candle.model_dump() for candle in request.candles]).assign(ticker=request.ticker)
        following = pd.DataFrame([item.model_dump() for item in request.next_contract])
        following = following[following["begin"] <= last]
        for column in ("open", "high", "low"):
            following[column] = following["close"]
        following = following.assign(volume=0, ticker=shift_ticker(request.ticker, 1))
        if not set(front["begin"]) & set(following["begin"][following["begin"] >= pd.Timestamp(last.date())]):
            raise InputDataError("Нет общих свечей двух контрактов за последний день")

        raw = pd.concat([front, following], ignore_index=True).assign(value=0)
        row = make_features(build_continuous_series(raw)).tail(1)
        missing = [name for name in self.meta["features"] if row[name].isna().any()]
        if missing:
            raise InputDataError(f"Не хватает истории для признаков: {', '.join(missing)}")
        return row

    @staticmethod
    def _check_front_contract(ticker: str, last: datetime) -> None:
        previous_expiry = contract_expiry(shift_ticker(ticker, -1))
        if not previous_expiry < pd.Timestamp(last.date()) <= contract_expiry(ticker):
            raise InputDataError(f"{ticker} не ближайший контракт на {last:%Y-%m-%d}")
