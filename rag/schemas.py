"""Les contrats du RAG (TP7, T2). Pydantic contrôle la forme d'une réponse, jamais sa vérité."""
from pydantic import BaseModel, Field, model_validator


class Citation(BaseModel):
    """Un extrait recopié d'un passage du cours."""

    source: str = Field(..., min_length=1, description="nom du fichier, tel que donné dans le passage")
    section: str = Field("", description="titre de la section")
    extrait: str = Field(..., min_length=1, description="phrase recopiée mot pour mot du passage")


class RagAnswer(BaseModel):
    """Ce que le modèle de langage doit renvoyer."""

    reponse: str = Field(..., min_length=1, description="réponse en français")
    citations: list[Citation] = Field(default_factory=list)
    confiance: float = Field(..., ge=0, le=1, description="entre 0 et 1")
    hors_corpus: bool = Field(..., description="true si les passages ne permettent pas de répondre")

    @model_validator(mode="after")
    def fonde_donc_cite(self) -> "RagAnswer":
        if self.hors_corpus and self.citations:
            raise ValueError("hors_corpus=true : la liste citations doit être vide")
        if not self.hors_corpus and not self.citations:
            raise ValueError("hors_corpus=false : il faut au moins une citation")
        return self


class AskRequest(BaseModel):
    """Corps de POST /v1/rag/ask."""

    question: str = Field(..., min_length=3, max_length=500)
    k: int = Field(4, ge=1, le=8, description="nombre de passages fournis au modèle")
    tp: str | None = Field(None, description="limiter à un TP, par exemple TP6")


class Passage(BaseModel):
    """Un passage retrouvé dans l'index."""

    score: float
    source: str
    section: str
    tp: str


class AskResponse(BaseModel):
    """Réponse de POST /v1/rag/ask, citations déjà vérifiées par le code."""

    reponse: str
    citations: list[Citation]
    citations_rejetees: list[Citation]
    confiance: float
    hors_corpus: bool
    llm_appele: bool
    essais: int
    latence_s: float
    passages: list[Passage]


class StatsResponse(BaseModel):
    """Réponse de GET /v1/rag/stats."""

    chunks: int
    sources: dict[str, int]
    modele_llm: str
    modele_embedding: str
    local: bool
    seuil: float
