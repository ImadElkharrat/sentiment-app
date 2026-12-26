"""Ce que partagent les pages du tableau de bord : les adresses des services et leur état."""
import os
from dataclasses import dataclass

import httpx
import streamlit as st

DEFAUTS = {
    "sentiment": os.environ.get("SENTIMENT_API_URL", "http://127.0.0.1:8000"),
    "rag": os.environ.get("RAG_API_URL", "http://127.0.0.1:8000"),
    "ollama": os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"),
    "mlflow": os.environ.get("MLFLOW_URL", "http://127.0.0.1:5000"),
}
COMMANDES = {
    "sentiment": "$env:RAG_ACTIF = '1'; uvicorn api.main:app --port 8000",
    "rag": "$env:RAG_ACTIF = '1'; uvicorn api.main:app --port 8000",
    "ollama": "lancer l'application Ollama (icône), puis : ollama pull qwen2.5:3b",
    "mlflow": "docker compose --profile tracking up -d mlflow",
}


@dataclass
class Etat:
    ok: bool
    resume: str
    detail: str = ""


def adresse(service: str) -> str:
    return str(st.session_state.get(f"url_{service}", DEFAUTS[service])).rstrip("/")


def barre_laterale() -> None:
    with st.sidebar.expander("Adresses des services"):
        for service, defaut in DEFAUTS.items():
            st.text_input(service, value=adresse(service) or defaut, key=f"url_{service}")


def obtenir(service: str, chemin: str, delai: float = 4) -> httpx.Response | None:
    try:
        return httpx.get(adresse(service) + chemin, timeout=delai)
    except httpx.HTTPError:
        return None


def etat_sentiment() -> Etat:
    r = obtenir("sentiment", "/health")
    if r is None:
        return Etat(False, "Injoignable")
    if r.status_code != 200:
        return Etat(False, f"Erreur {r.status_code}")
    return Etat(True, "En service", r.json().get("model", ""))


def etat_rag() -> Etat:
    r = obtenir("rag", "/v1/rag/stats")
    if r is None:
        return Etat(False, "Injoignable")
    if r.status_code == 404:
        return Etat(False, "API sans le RAG (RAG_ACTIF=1 manquant)")
    if r.status_code != 200:
        return Etat(False, f"Erreur {r.status_code}")
    d = r.json()
    return Etat(d["chunks"] > 0, f"{d['chunks']} chunks", f"{d['modele_llm']} · seuil {d['seuil']}")


def etat_ollama() -> Etat:
    r = obtenir("ollama", "/api/tags")
    if r is None or r.status_code != 200:
        return Etat(False, "Injoignable")
    modeles = [m["name"] for m in r.json().get("models", [])]
    return Etat(bool(modeles), f"{len(modeles)} modèle(s)", ", ".join(modeles))


def etat_mlflow() -> Etat:
    r = obtenir("mlflow", "/health")
    if r is None or r.status_code != 200:
        return Etat(False, "Arrêté (facultatif)")
    return Etat(True, "En service", adresse("mlflow"))


def carte(colonne, titre: str, service: str, etat: Etat) -> None:
    with colonne.container(border=True):
        st.markdown(f"**{titre}**")
        (st.success if etat.ok else st.error)(etat.resume)
        if etat.detail:
            st.caption(etat.detail)
        if not etat.ok:
            st.code(COMMANDES[service], language="powershell")
