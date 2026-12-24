import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Query, status

from app import crud
from app.dependencies import CurrentUser, PredictorDep, SessionDep
from app.schemas import ForwardRequest, InfoResponse, PredictionResponse, Signal
from app.services.predictor import InputDataError

router = APIRouter(tags=["predictions"])

EXAMPLE = json.loads((Path(__file__).resolve().parents[2] / "examples" / "forward_request.json").read_text())


@router.get("/info", summary="Описание сервиса и модели")
def info(predictor: PredictorDep) -> InfoResponse:
    return InfoResponse(
        service="CNY/RUB futures forecast",
        description="Прогноз направления цены фьючерса CNY/RUB (серия CR) по 10-минутным свечам",
        model=predictor.meta["model"],
        horizon_minutes=predictor.meta["horizon_minutes"],
        test_roc_auc=predictor.meta["test_metrics"]["ROC-AUC"],
    )


@router.post("/forward", summary="Прогноз на следующие 10 минут")
def forward(request: Annotated[ForwardRequest, Body(openapi_examples={"CRU6": {"value": EXAMPLE}})],
            predictor: PredictorDep, session: SessionDep) -> PredictionResponse:
    try:
        result = predictor.predict(request)
    except InputDataError as error:
        raise HTTPException(422, str(error)) from error
    return PredictionResponse.model_validate(crud.add_prediction(session, result))


@router.get("/history", summary="Сохранённые прогнозы")
def history(session: SessionDep, limit: Annotated[int, Query(gt=0, le=100)] = 20,
            offset: Annotated[int, Query(ge=0)] = 0, signal: Signal | None = None) -> list[PredictionResponse]:
    return [PredictionResponse.model_validate(item)
            for item in crud.list_predictions(session, limit, offset, signal)]


@router.delete("/history/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Удалить прогноз (нужен JWT)")
def delete_prediction(prediction_id: int, user: CurrentUser, session: SessionDep) -> None:
    if not crud.delete_prediction(session, prediction_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Прогноз не найден")
