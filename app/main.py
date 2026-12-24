from fastapi import FastAPI

from app.routers import auth, predictions

app = FastAPI(title="Прогноз фьючерса CNY/RUB", version="1.0.0")
app.include_router(predictions.router)
app.include_router(auth.router)
