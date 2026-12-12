"""Les routes du RAG (TP7, T6) : POST /v1/rag/ask et GET /v1/rag/stats.

L'application qui inclut ce routeur crée le pipeline une fois, au démarrage, dans app.state.rag.
"""
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from rag.schemas import AskRequest, AskResponse, StatsResponse

logger = logging.getLogger("sentiment_api")
router = APIRouter(prefix="/v1/rag", tags=["rag"])


def _pipeline(request: Request) -> Any:
    pipeline = getattr(request.app.state, "rag", None)
    if pipeline is None:
        raise HTTPException(status_code=503, detail="RAG non chargé")
    return pipeline


@router.post("/ask", response_model=AskResponse, summary="Interroger le cours")
def ask(corps: AskRequest, request: Request) -> Any:
    """Réponse citée, ou abstention (hors_corpus = true). 503 si le modèle de langage est injoignable."""
    pipeline = _pipeline(request)
    try:
        return pipeline.ask(corps.question, corps.k, corps.tp)
    except Exception:
        # Le détail va dans le journal : il peut contenir l'adresse du serveur ou un extrait du prompt.
        logger.exception("Échec du RAG")
        raise HTTPException(status_code=503, detail="Modèle de langage injoignable ou en erreur") from None


@router.get("/stats", response_model=StatsResponse, summary="État de l'index et du modèle")
def stats(request: Request) -> Any:
    return _pipeline(request).stats()
