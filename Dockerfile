# Image de l'API de sentiment (TP6, version finale) : deux étapes.
#   docker build -t sentiment-api:v3 .
#   docker run -d -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v3
# Le modèle n'est pas dans l'image : il est monté en lecture seule dans /models.

# --- Étape 1 : construire l'environnement Python -------------------------------
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

# --- Étape 2 : l'image servie, sans pip ni fichiers de construction -------------
FROM python:3.12-slim AS runtime
ENV PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODEL_PATH=/models/sentiment.joblib
RUN useradd --create-home --uid 10001 appuser
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY sentiment_app ./sentiment_app
COPY api ./api
USER appuser
EXPOSE 8000
# Pas de curl dans l'image slim : le contrôle de santé appelle /health avec Python.
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
# Forme exec : uvicorn reçoit directement les signaux (arrêt propre avec docker stop).
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
