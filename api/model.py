"""Raccord entre l'API et le paquet installable de sentiment."""
import logging
import os
from pathlib import Path
from typing import Literal, TypedDict

from sentiment_app.predict import charger_modele
from sentiment_app.predict import predict as _predict

logger = logging.getLogger("uvicorn.error")

ContractLabel = Literal["POSITIVE", "NEGATIVE", "INDETERMINE"]
MODEL_LABELS = {"positive", "negative"}


class ApiPrediction(TypedDict):
    label: ContractLabel
    score: float
    text: str


class SentimentClassifier:
    """Enveloppe du modèle TP2 avec l'interface attendue par l'API."""

    model_name = "tfidf-logreg (TP2, models/sentiment.joblib)"

    def __init__(self, path: Path | None = None) -> None:
        self.pipeline = charger_modele(path) if path is not None else charger_modele()
        classes = set(getattr(self.pipeline, "classes_", []))
        if not classes or not classes.issubset(MODEL_LABELS):
            raise ValueError(f"classes de modèle inattendues : {sorted(classes)!r}")
        if path is not None:
            self.model_name = f"tfidf-logreg (TP2, {path})"
            logger.info("Modèle chargé depuis %s", path)

    def predict(self, text: str) -> ApiPrediction:
        """Renvoie {'label': 'POSITIVE'|'NEGATIVE', 'score': float, 'text': aperçu}."""
        r = _predict(text, modele=self.pipeline)
        return {"label": r["label"], "score": r["score"], "text": text[:100]}


def load_model(path: Path | None = None) -> SentimentClassifier:
    """Charge le modèle configuré pour l'API ou celui du paquet par défaut."""
    if path is None:
        configured = os.getenv("MODEL_PATH")
        path = Path(configured) if configured else None
    return SentimentClassifier(path)
