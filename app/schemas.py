"""Схемы запросов и ответов (Pydantic v2)."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, model_validator

Price = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Signal = Literal["long", "short", "hold"]


class Candle(BaseModel):
    """10-минутная свеча ближайшего контракта."""

    begin: NaiveDatetime = Field(description="Начало свечи, московское время")
    open: Price
    high: Price
    low: Price
    close: Price
    volume: int = Field(ge=0)

    @model_validator(mode="after")
    def check_prices(self):
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise ValueError("high и low должны ограничивать open и close")
        return self


class ClosePrice(BaseModel):
    """Цена закрытия свечи следующего контракта (нужна для признака контанго)."""

    begin: NaiveDatetime
    close: Price


class ForwardRequest(BaseModel):
    ticker: str = Field(pattern=r"^CR[HMUZ]\d$", description="Ближайший контракт", examples=["CRU6"])
    candles: list[Candle] = Field(min_length=85, max_length=2000,
                                  description="Свечи по последнюю закрытую, история больше суток")
    next_contract: list[ClosePrice] = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def check_times(self):
        for name in ("candles", "next_contract"):
            times = [item.begin for item in getattr(self, name)]
            if len(set(times)) != len(times):
                raise ValueError(f"{name}: время свечей не должно повторяться")
            if any(t.minute % 10 or t.second or t.microsecond for t in times):
                raise ValueError(f"{name}: свечи должны начинаться ровно в :00, :10, ..., :50")
        return self


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    ticker: str
    candle_begin: datetime = Field(description="Последняя свеча, от которой сделан прогноз")
    probability_up: float = Field(description="Вероятность роста цены за следующие 10 минут")
    direction: Literal["up", "down"]
    signal: Signal


class InfoResponse(BaseModel):
    service: str
    description: str
    model: str
    horizon_minutes: int
    test_roc_auc: float


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
