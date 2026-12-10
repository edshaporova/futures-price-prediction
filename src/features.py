"""Признаки и целевая переменная для прогноза направления цены фьючерса CNY/RUB.

Все признаки в момент t используют только информацию до закрытия свечи t включительно.
Целевая переменная — знак лог-доходности индекса rprice за следующие `horizon_min` минут.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_GROUPS = {
    "returns": ["r_1", "r_lag_1", "r_lag_2", "r_lag_3"],
    "momentum_candle": ["ret_30m", "ret_1h", "ret_4h", "ret_1d", "body_rel", "range_rel", "close_pos"],
    "volatility_volume": ["vol_1h", "vol_1d", "vol_ratio", "log_volume", "volume_rel_1d"],
    "time_session": ["hour_sin", "hour_cos", "dow", "is_morning", "is_evening", "is_weekend",
                     "first_candle", "minutes_since_prev"],
    "market_structure": ["carry_annual", "carry_change_1d", "zscore_1d", "rsi_14", "days_to_expiry"],
}
DAY = 84  # число 10-минутных свечей в типичном торговом дне

BASE_FEATURES = [f for group in FEATURE_GROUPS.values() for f in group]

# Сконструированные признаки (feature engineering, проверяются отдельно в ML.ipynb):
# доходности, нормированные на текущую волатильность, и взаимодействие разворота с вечерней сессией
ENGINEERED_FEATURES = ["r_1_norm", "body_norm", "ret_30m_norm", "ret_1h_norm", "ret_1d_norm",
                       "r_1_x_evening", "r_1_x_volume_rel"]
ALL_FEATURES = BASE_FEATURES + ENGINEERED_FEATURES


def _value_at_offset(df: pd.DataFrame, col: str, offset: pd.Timedelta, direction: str,
                     tolerance: pd.Timedelta | None = None, exact: bool = False) -> pd.Series:
    """Значение `col` в момент begin ± offset (asof-поиск по времени, без заглядывания вперёд для признаков)."""
    left = pd.DataFrame({"key": df["begin"] + offset})
    right = df[["begin", col]].rename(columns={"begin": "key", col: "val"})
    if exact:
        out = left.merge(right, on="key", how="left")
    else:
        out = pd.merge_asof(left.sort_values("key"), right, on="key", direction=direction, tolerance=tolerance)
        out = out.set_index(left.sort_values("key").index).sort_index()
    return pd.Series(out["val"].to_numpy(), index=df.index)


def make_features(s: pd.DataFrame) -> pd.DataFrame:
    s = s.sort_values("begin").reset_index(drop=True).copy()
    lp = s["log_rprice"]
    f = pd.DataFrame({"begin": s["begin"], "ticker": s["ticker"], "close": s["close"]})

    # Доходности и импульс
    f["r_1"] = s["log_return"]
    for k in (1, 2, 3):
        f[f"r_lag_{k}"] = s["log_return"].shift(k)
    for name, minutes in [("ret_30m", 30), ("ret_1h", 60), ("ret_4h", 240), ("ret_1d", 1440)]:
        # backward-asof: последняя цена не позже t - X (через ночь/выходные — от последней свечи до перерыва)
        past = _value_at_offset(s, "log_rprice", -pd.Timedelta(minutes=minutes), "backward",
                                tolerance=pd.Timedelta(days=4))
        f[name] = lp - past

    # Форма свечи (относительно цены)
    rng = (s["high"] - s["low"]).replace(0, np.nan)
    f["body_rel"] = (s["close"] - s["open"]) / s["close"]
    f["range_rel"] = (s["high"] - s["low"]) / s["close"]
    f["close_pos"] = ((s["close"] - s["low"]) / rng).fillna(0.5)

    # Волатильность и объём
    f["vol_1h"] = s["log_return"].rolling(6, min_periods=4).std()
    # «день» = 84 свечи (~ одна торговая сессия 10-минуток); окно по строкам не рвётся на выходных
    f["vol_1d"] = s["log_return"].rolling(DAY, min_periods=20).std()
    f["vol_ratio"] = f["vol_1h"] / f["vol_1d"]
    f["log_volume"] = np.log1p(s["volume"])
    f["volume_rel_1d"] = f["log_volume"] - f["log_volume"].rolling(DAY, min_periods=20).mean()

    # Время и сессии
    hour = s["begin"].dt.hour + s["begin"].dt.minute / 60
    f["hour_sin"], f["hour_cos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    f["dow"] = s["begin"].dt.dayofweek
    f["is_morning"] = (hour < 10).astype(int)
    f["is_evening"] = (hour >= 19).astype(int)
    f["is_weekend"] = (f["dow"] >= 5).astype(int)
    gap = s["begin"].diff().dt.total_seconds() / 60
    f["minutes_since_prev"] = np.log1p(gap.fillna(10))
    f["first_candle"] = (gap > 60).astype(int)

    # Рыночная структура
    f["carry_annual"] = s["carry_annual"].ffill()
    f["carry_change_1d"] = f["carry_annual"] - _value_at_offset(
        f.assign(begin=s["begin"]), "carry_annual", -pd.Timedelta(days=1), "backward", tolerance=pd.Timedelta(days=4))
    roll_px = s["rolled_close"].rolling(DAY, min_periods=20)
    f["zscore_1d"] = (s["rolled_close"] - roll_px.mean()) / roll_px.std()
    delta = s["rolled_close"].diff()
    gain, loss = delta.clip(lower=0).rolling(14).mean(), (-delta.clip(upper=0)).rolling(14).mean()
    f["rsi_14"] = (100 - 100 / (1 + gain / loss.replace(0, np.nan))).fillna(50)
    f["days_to_expiry"] = s["days_to_expiry"]

    # Feature engineering: масштаб движения относительно текущей волатильности
    vol = f["vol_1d"].replace(0, np.nan)
    f["r_1_norm"] = f["r_1"] / vol
    f["body_norm"] = f["body_rel"] / vol
    f["ret_30m_norm"] = f["ret_30m"] / (vol * np.sqrt(3))
    f["ret_1h_norm"] = f["ret_1h"] / (vol * np.sqrt(6))
    f["ret_1d_norm"] = f["ret_1d"] / (vol * np.sqrt(84))
    f["r_1_x_evening"] = f["r_1_norm"] * f["is_evening"]
    f["r_1_x_volume_rel"] = f["r_1_norm"] * f["volume_rel_1d"]
    return f


def make_target(s: pd.DataFrame, horizon_min: int) -> pd.Series:
    """Лог-доходность индекса rprice от закрытия свечи t до закрытия свечи, начавшейся ровно через horizon_min минут."""
    s = s.sort_values("begin").reset_index(drop=True)
    future = _value_at_offset(s, "log_rprice", pd.Timedelta(minutes=horizon_min), "forward", exact=True)
    return future - s["log_rprice"]


class Winsorizer:
    """Обрезает каждый признак по квантилям, посчитанным на обучающей выборке (устойчивость к выбросам)."""

    def __init__(self, lower: float = 0.005, upper: float = 0.995):
        self.lower, self.upper = lower, upper

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lo_, self.hi_ = np.nanquantile(X, self.lower, axis=0), np.nanquantile(X, self.upper, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.lo_, self.hi_)

    def fit_transform(self, X, y=None):
        return self.fit(X, y).transform(X)

    def get_params(self, deep=True):
        return {"lower": self.lower, "upper": self.upper}

    def set_params(self, **params):
        for k, v in params.items():
            setattr(self, k, v)
        return self
