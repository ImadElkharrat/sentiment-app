"""Le pipeline complet (TP7, T6) : chercher, générer, vérifier. Trois barrières dans ask().

1. Le seuil : si aucun passage n'est assez proche, le modèle de langage n'est pas appelé.
2. La sortie structurée : un objet conforme au schéma, ou une abstention.
3. La vérification des citations : un extrait absent des passages est retiré ; s'il n'en reste
   aucun, la réponse est remplacée par une abstention.
"""
import re
import time
import unicodedata
from typing import Protocol

from llm.client import LLMConfig, chat
from rag.config import RagConfig
from rag.prompts import messages, retablir
from rag.retrieve import Hit, Retriever
from rag.schemas import AskResponse, Citation, Passage, RagAnswer, StatsResponse
from rag.structured import GenerationInterrompue, Messages, SortieInvalide, ask_structured

ABSTENTION = "Je ne trouve pas la réponse dans le cours."
EXTRAIT_MIN = 8  # en caractères : « le » figure partout et ne prouve rien


class Appel(Protocol):
    def __call__(self, conversation: Messages) -> str: ...


def normaliser(texte: str) -> str:
    """Ne garde que les mots, dans l'ordre : casse, ponctuation et mise en page ne prouvent rien.

    Le modèle recopie par exemple une ligne de tableau en remplaçant « | » par « : ».
    """
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", texte).casefold()))


def verifier_citations(citations: list[Citation], hits: list[Hit]) -> tuple[list[Citation], list[Citation]]:
    """(acceptées, rejetées) : l'extrait doit figurer dans un passage fourni, de la source annoncée."""
    acceptees, rejetees = [], []
    for c in citations:
        extrait = normaliser(c.extrait)
        trouve = next((h for h in hits if h.source == c.source and extrait in normaliser(h.texte)), None)
        if trouve and len(extrait) >= EXTRAIT_MIN:
            acceptees.append(c.model_copy(update={"section": trouve.section}))
        else:
            rejetees.append(c)
    return acceptees, rejetees


class RagPipeline:
    """Créé une fois, au démarrage de l'API : l'index et les réglages sont lus à ce moment-là."""

    def __init__(self, config: RagConfig | None = None, llm: LLMConfig | None = None,
                 appeler: Appel | None = None) -> None:
        self.config = config or RagConfig.depuis_env()
        self.llm = llm or LLMConfig.depuis_env()
        self.retriever = Retriever(self.config)
        self._appeler: Appel = appeler or self._appeler_llm

    def _appeler_llm(self, conversation: Messages) -> str:
        from openai import APIStatusError

        try:
            return chat(conversation, self.llm, json_mode=True).texte
        except APIStatusError as erreur:
            if "repeat limit" in str(erreur):
                raise GenerationInterrompue(str(erreur)) from erreur
            raise

    def ask(self, question: str, k: int = 4, tp: str | None = None) -> AskResponse:
        debut = time.perf_counter()
        hits = self.retriever.search(question, k, tp)
        reponse, confiance, hors, essais = ABSTENTION, 0.0, True, 0
        citations: list[Citation] = []
        rejetees: list[Citation] = []

        franchi = bool(hits) and hits[0].score >= self.config.seuil  # barrière 1
        if franchi:
            try:  # barrière 2
                resultat = ask_structured(messages(question, hits), RagAnswer, self._appeler)
                objet, essais = resultat.objet, resultat.essais
                proposees = [c.model_copy(update={"extrait": retablir(c.extrait)}) for c in objet.citations]
                citations, rejetees = verifier_citations(proposees, hits)  # barrière 3
                if citations:  # sans preuve, rien de ce que dit le modèle n'est montré
                    reponse, confiance, hors = retablir(objet.reponse), objet.confiance, False
            except SortieInvalide:
                essais = 2
        return AskResponse(
            reponse=reponse, citations=citations, citations_rejetees=rejetees, confiance=confiance,
            hors_corpus=hors, llm_appele=franchi, essais=essais,
            latence_s=round(time.perf_counter() - debut, 2),
            passages=[Passage(score=h.score, source=h.source, section=h.section, tp=h.tp) for h in hits])

    def reindexer(self, vider: bool = False) -> dict:
        """Réingère data/corpus dans l'index déjà ouvert : l'API voit les changements sans redémarrer."""
        from rag.config import CORPUS
        from rag.ingest import ingerer

        index = self.retriever.index
        if vider:  # un document retiré ou raccourci : l'ingestion seule ne supprime rien
            index.vider()
        bilan = ingerer(CORPUS, index, self.config)
        return {"total": index.total(), "vide": vider,
                "documents": [{"source": s, "chunks": n, "tronques": t} for s, n, t in bilan]}

    def verifier_seuil(self) -> dict:
        """Le seuil est-il encore sous la pire question du cours ? (T7, à refaire après chaque ajout)."""
        from rag.eval import evaluer_recherche, lire

        mesures = evaluer_recherche(self.retriever, lire())
        return {**mesures, "seuil": self.config.seuil,
                "ok": mesures["score_top_min_in"] >= self.config.seuil}

    def stats(self) -> StatsResponse:
        return StatsResponse(
            chunks=self.retriever.index.total(), sources=self.retriever.index.sources(),
            modele_llm=self.llm.model, modele_embedding=self.config.emb_model,
            local=self.llm.local, seuil=self.config.seuil)
