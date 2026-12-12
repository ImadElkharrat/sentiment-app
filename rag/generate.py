"""Génération : prompt avec contexte délimité, réponse JSON validée, citations vérifiées."""
from __future__ import annotations

import os

from llm.client import LLMClient
from rag.prompts import SYSTEM_RAG
from rag.retrieve import Hit, Retriever
from rag.schemas import Citation, RagAnswer
from rag.structured import ask_structured

SEUIL_PERTINENCE = float(os.getenv("RAG_SEUIL", "0.60"))   # garde-fou grossier : en dessous, abstention sans appel LLM


def formater_contexte(hits: list[Hit]) -> str:
    """Chaque passage est numéroté et délimité ; la source est donnée pour la citation."""
    blocs = []
    for i, h in enumerate(hits, 1):
        blocs.append(f'<passage n="{i}" source="{h.source}" section="{h.section}">\n{h.texte}\n</passage>')
    return "<contexte>\n" + "\n".join(blocs) + "\n</contexte>"


def verifier_citations(reponse: RagAnswer, hits: list[Hit]) -> tuple[RagAnswer, list[Citation]]:
    """Garde les citations dont l'extrait figure vraiment dans un passage fourni."""
    def normal(s: str) -> str:
        return " ".join(s.split()).lower()

    textes: dict[str, list[tuple[Hit, str]]] = {}
    for h in hits:
        textes.setdefault(h.source, []).append((h, normal(h.texte)))
    valides, rejetees = [], []
    for c in reponse.citations:
        extrait = normal(c.extrait)
        correspondances = [h for h, texte in textes.get(c.source, []) if extrait and extrait in texte]
        if correspondances:
            passage = next((h for h in correspondances if h.section == c.section), correspondances[0])
            valides.append(c.model_copy(update={"section": passage.section}))
        else:
            rejetees.append(c)
    if not valides and not reponse.hors_corpus:
        # Aucune citation vérifiable : on dégrade en abstention plutôt que de livrer une réponse non fondée.
        reponse = RagAnswer(
            reponse="Je ne peux pas étayer de réponse à partir du cours.",
            citations=[], confiance=min(reponse.confiance, 0.3), hors_corpus=True,
        )
    else:
        reponse = reponse.model_copy(update={"citations": valides})
    return reponse, rejetees


class RagPipeline:
    def __init__(self, llm: LLMClient | None = None, retriever: Retriever | None = None) -> None:
        self.llm = llm or LLMClient()
        self.retriever = retriever or Retriever()

    def ask(self, question: str, k: int = 4, tp: str | None = None) -> dict:
        hits = self.retriever.search(question, k=k, tp=tp)
        if not hits or hits[0].score < SEUIL_PERTINENCE:
            reponse = RagAnswer(
                reponse="Le cours ne semble pas traiter cette question.",
                citations=[], confiance=0.0, hors_corpus=True,
            )
            return {"answer": reponse.model_dump(), "hits": [h.__dict__ for h in hits], "citations_rejetees": 0, "llm_appele": False}

        user = formater_contexte(hits) + f"\n\nQuestion : {question}"
        try:
            brute = ask_structured(self.llm, RagAnswer, SYSTEM_RAG, user)
        except Exception as err:                      # JSON invalide deux fois, délai, serveur absent
            brute = RagAnswer(reponse=f"Réponse indisponible ({type(err).__name__}).",
                              citations=[], confiance=0.0, hors_corpus=True)
        reponse, rejetees = verifier_citations(brute, hits)
        return {
            "answer": reponse.model_dump(),
            "hits": [h.__dict__ for h in hits],
            "citations_rejetees": len(rejetees),
            "llm_appele": True,
            "latence_s": round(self.llm.last_latency_s, 2),
        }
