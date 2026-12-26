"""Client HTTP du RAG pour les interfaces (TP7) : l'assistant et le tableau de bord ne parlent qu'à l'API."""
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

RAG_API_URL = os.environ.get("RAG_API_URL", "http://127.0.0.1:8000")
COMMANDE_API = "$env:RAG_ACTIF = '1'; uvicorn api.main:app --port 8000"
INJOIGNABLE = f"API injoignable : lancez-la dans sa fenêtre avec  {COMMANDE_API}"
SANS_RAG = f"L'API tourne sans le RAG : relancez-la avec  {COMMANDE_API}"
QUESTION_MIN = 3


@dataclass
class Resultat:
    """Une réponse de l'API, ou un message prêt à afficher."""

    ok: bool
    donnees: dict[str, Any] = field(default_factory=dict)
    message: str = ""


def appeler(methode: str, chemin: str, base: str = RAG_API_URL, delai: float = 10, **options: Any) -> Resultat:
    try:
        r = httpx.request(methode, base.rstrip("/") + chemin, timeout=delai, **options)
    except httpx.TimeoutException:
        return Resultat(False, message="L'API n'a pas répondu à temps (modèle en cours de chargement ?).")
    except httpx.TransportError:
        return Resultat(False, message=INJOIGNABLE)
    if r.status_code == 200:
        return Resultat(True, r.json())
    if r.status_code == 404 and chemin.startswith("/v1/rag"):
        return Resultat(False, message=SANS_RAG)
    try:
        detail = r.json().get("detail")
    except ValueError:
        detail = r.text[:200]
    return Resultat(False, message=f"Erreur {r.status_code} : {detail}")


def stats(base: str = RAG_API_URL) -> Resultat:
    return appeler("GET", "/v1/rag/stats", base)


def demander(question: str, k: int = 4, tp: str | None = None, base: str = RAG_API_URL) -> Resultat:
    """Une question de moins de 3 caractères est refusée ici, avant tout appel à l'API."""
    if len(question.strip()) < QUESTION_MIN:
        return Resultat(False, message=f"Question trop courte : {QUESTION_MIN} caractères au moins.")
    corps: dict[str, Any] = {"question": question.strip(), "k": k}
    if tp:
        corps["tp"] = tp
    return appeler("POST", "/v1/rag/ask", base, delai=300, json=corps)


def reindexer(vider: bool = False, base: str = RAG_API_URL) -> Resultat:
    return appeler("POST", "/v1/rag/ingest", base, delai=600, params={"vider": str(vider).lower()})


def verifier_seuil(base: str = RAG_API_URL) -> Resultat:
    return appeler("POST", "/v1/rag/seuil", base, delai=300)
