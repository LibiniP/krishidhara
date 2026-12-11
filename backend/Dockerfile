# syntax=docker/dockerfile:1
# KrishiDhara FastAPI backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv

# mlflow is only used for training (ml/train_model.py), so it is left out of the server image.
COPY requirements.txt .
# The pip cache is kept between builds, so on a slow or unstable connection a retry continues where it stopped.
RUN --mount=type=cache,target=/root/.cache/pip \
    grep -v -i '^mlflow' requirements.txt > requirements.docker.txt \
    && pip install --default-timeout=120 --retries 10 -r requirements.docker.txt

# App code + the trained model (app/ml_models/irrigation_model.joblib)
COPY app ./app
COPY scripts ./scripts

RUN useradd --create-home appuser && chown -R appuser /srv
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
