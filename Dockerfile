FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /service

COPY requirements-service.txt .
RUN pip install --no-cache-dir -r requirements-service.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY src ./src
COPY models ./models
COPY examples ./examples

RUN useradd --no-create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
