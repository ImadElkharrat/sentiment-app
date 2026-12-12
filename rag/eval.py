"""Évaluation du RAG (TP7, T7).

  python -m rag.eval --recherche   # recherche seule, sans modèle de langage : quelques secondes
  python -m rag.eval               # pipeline complet : plusieurs minutes
"""
import argparse
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from rag.config import RACINE
from rag.generate import RagPipeline, normaliser
from rag.retrieve import Hit, Retriever

QUESTIONS = RACINE / "data" / "eval" / "questions.jsonl"
CIBLES = {"exactitude_citations": 0.8, "fidelite_mots_cles": 0.7, "abstention_hors_corpus": 0.8}


@dataclass(frozen=True)
class Cas:
    question: str
    hors_corpus: bool
    sources: list[str] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)
    mots_cles: list[str] = field(default_factory=list)


def lire(fichier: Path = QUESTIONS) -> list[Cas]:
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    return [Cas(**json.loads(ligne)) for ligne in lignes if ligne.strip()]


def pertinent(hit: Hit, cas: Cas) -> bool:
    section = normaliser(hit.section)
    return hit.source in cas.sources and (
        not cas.sections or any(normaliser(s) in section for s in cas.sections))


def contient_info(hit: Hit, cas: Cas) -> bool:
    """Plus strict que pertinent() : le passage contient la réponse, pas seulement le bon document."""
    texte = normaliser(hit.texte)
    return pertinent(hit, cas) and all(normaliser(m) in texte for m in cas.mots_cles)


def part(valeurs: list[bool]) -> float:
    return round(sum(valeurs) / len(valeurs), 2) if valeurs else 0.0


def evaluer_recherche(retriever: Retriever, cas: list[Cas], k: int = 4) -> dict[str, float]:
    rappels: list[bool] = []
    infos: list[bool] = []
    dedans: list[float] = []
    dehors: list[float] = []
    for c in cas:
        hits = retriever.search(c.question, k)
        score = hits[0].score if hits else 0.0
        (dehors if c.hors_corpus else dedans).append(score)
        marque = "hors corpus"
        if not c.hors_corpus:
            rappels.append(any(pertinent(h, c) for h in hits))
            infos.append(any(contient_info(h, c) for h in hits))
            marque = "trouvé" if infos[-1] else "doc seul" if rappels[-1] else "MANQUÉ"
        print(f"{score:.2f}  {marque:12s} {c.question}")
    return {"rappel@k": part(rappels), "info@k": part(infos),
            "score_top_min_in": round(min(dedans), 2),
            "score_top_max_out": round(max(dehors), 2)}


def evaluer_complet(pipeline: RagPipeline, cas: list[Cas]) -> dict[str, float]:
    citees: list[bool] = []
    fideles: list[bool] = []
    abstentions: list[bool] = []
    appels = rejets = 0
    debut = time.perf_counter()
    for c in cas:
        r = pipeline.ask(c.question)
        appels += r.llm_appele
        rejets += len(r.citations_rejetees)
        if c.hors_corpus:
            abstentions.append(r.hors_corpus)
        else:
            citees.append(any(x.source in c.sources for x in r.citations))
            texte = normaliser(r.reponse)
            fideles.append(not r.hors_corpus and all(normaliser(m) in texte for m in c.mots_cles))
        print(f"attendu_hors={c.hors_corpus!s:5} obtenu_hors={r.hors_corpus!s:5} "
              f"{r.latence_s:5.1f} s  {c.question}\n      -> {r.reponse[:150]}", flush=True)
    return {"exactitude_citations": part(citees), "fidelite_mots_cles": part(fideles),
            "abstention_hors_corpus": part(abstentions), "appels_llm": appels,
            "citations_rejetees": rejets, "duree_s": round(time.perf_counter() - debut, 1)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Évaluer le RAG")
    parser.add_argument("--recherche", action="store_true", help="la recherche seule, sans modèle")
    args = parser.parse_args()
    cas = lire()
    resultats = (evaluer_recherche(Retriever(), cas) if args.recherche
                 else evaluer_complet(RagPipeline(), cas))
    print(f"\n{len(cas)} questions, dont {sum(c.hors_corpus for c in cas)} hors corpus")
    for nom, valeur in resultats.items():
        print(f"{nom:24s} {valeur}" + (f"   (cible {CIBLES[nom]})" if nom in CIBLES else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
