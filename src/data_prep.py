"""Подготовка непрерывного ряда фьючерсов CNY/RUB (серия CR) из сырых 10-минутных свечей MOEX.

Логика повторяет EDA_CNYRUB_futures.ipynb (раздел 3):
front-contract ряд с переключением после экспирации, синхронные roll gaps,
аддитивная корректировка и доходность по методике López de Prado.
Дополнительно к каждой свече добавляется цена следующего контракта (для признака контанго).
"""
from pathlib import Path

import numpy as np
import pandas as pd

MONTH_CODES = {"H": 3, "M": 6, "U": 9, "Z": 12}


def contract_expiry(ticker: str) -> pd.Timestamp:
    """Последний торговый день контракта CR: третий четверг месяца исполнения."""
    year, month = 2020 + int(ticker[3]), MONTH_CODES[ticker[2]]
    first_day = pd.Timestamp(year, month, 1)
    return first_day + pd.Timedelta(days=(3 - first_day.dayofweek) % 7 + 14)


def load_raw(path) -> pd.DataFrame:
    return pd.read_csv(Path(path), parse_dates=["begin", "end"])


def build_continuous_series(raw: pd.DataFrame) -> pd.DataFrame:
    """Front-contract ряд с roll-корректировкой, доходностями и ценой следующего контракта."""
    raw = raw.sort_values(["ticker", "begin"]).reset_index(drop=True).copy()
    order = sorted(raw["ticker"].unique(), key=contract_expiry)
    expiry = pd.Series({t: contract_expiry(t) for t in order})
    exp_values = expiry.to_numpy()

    raw["date"] = raw["begin"].dt.normalize()
    pos = np.searchsorted(exp_values, raw["date"].to_numpy(), side="left")
    raw["nearest"] = expiry.index.to_numpy()[pos]
    front = raw[raw["ticker"] == raw["nearest"]].sort_values("begin").reset_index(drop=True)

    # Синхронные roll gaps: последняя общая свеча старого и нового контракта в день экспирации
    data_end = raw["begin"].max()
    gaps = {}
    cumulative = 0.0
    for old, new in zip(order[:-1], order[1:]):
        if expiry[old] > data_end:
            break
        day = raw[raw["ticker"].isin([old, new]) & (raw["date"] == expiry[old])]
        common = day.pivot(index="begin", columns="ticker", values="close").dropna()
        last = common.index.max()
        cumulative += common.at[last, new] - common.at[last, old]
        gaps[new] = cumulative
    front["roll_adjustment"] = front["ticker"].map(gaps).fillna(0.0)
    for col in ["open", "high", "low", "close"]:
        front[f"rolled_{col}"] = front[col] - front["roll_adjustment"]

    front["return_ldp"] = front["rolled_close"].diff() / front["close"].shift(1)
    front["log_return"] = np.log1p(front["return_ldp"])
    front["rprice"] = (1 + front["return_ldp"].fillna(0)).cumprod()
    front["log_rprice"] = np.log(front["rprice"])

    # Цена следующего контракта в тот же момент времени (для контанго)
    front["expiry"] = front["ticker"].map(expiry)
    next_ticker = {t: order[i + 1] for i, t in enumerate(order[:-1])}
    front["next_ticker"] = front["ticker"].map(next_ticker)
    next_prices = raw[["begin", "ticker", "close"]].rename(columns={"ticker": "next_ticker", "close": "next_close"})
    front = front.merge(next_prices, on=["begin", "next_ticker"], how="left")
    front["next_close"] = front.groupby("ticker")["next_close"].ffill(limit=6)   # не старше часа
    next_expiry = front["next_ticker"].map(expiry)
    dt_years = (next_expiry - front["expiry"]).dt.days / 365
    front["carry_annual"] = np.log(front["next_close"] / front["close"]) / dt_years
    front["days_to_expiry"] = (front["expiry"] - front["date"]).dt.days
    return front.drop(columns=["value", "nearest"])
