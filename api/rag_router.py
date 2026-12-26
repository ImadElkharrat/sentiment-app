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


@router.post("/ingest", summary="Réindexer data/corpus sans redémarrer l'API")
def ingest(request: Request, vider: bool = False) -> Any:
    """vider=true après un retrait ou une modification qui raccourcit un document.

    À n'exposer qu'en localhost : réindexer, c'est donner au modèle ce qui est dans le corpus (T8).
    """
    pipeline = _pipeline(request)
    try:
        return pipeline.reindexer(vider)
    except Exception:
        logger.exception("Échec de la réindexation")
        raise HTTPException(status_code=500, detail="Réindexation impossible : voir le journal de l'API") from None


@router.post("/seuil", summary="Revérifier le seuil sur data/eval/questions.jsonl")
def seuil(request: Request) -> Any:
    return _pipeline(request).verifier_seuil()
