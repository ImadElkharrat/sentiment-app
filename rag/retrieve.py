"""La recherche des passages les plus proches d'une question (TP7, T5)."""
from dataclasses import dataclass

from rag import embeddings
from rag.config import RagConfig
from rag.index import Index


@dataclass(frozen=True)
class Hit:
    score: float
    source: str
    section: str
    tp: str
    texte: str


class Retriever:
    def __init__(self, config: RagConfig | None = None) -> None:
        self.config = config or RagConfig.depuis_env()
        self.index = Index(self.config.chroma_dir)
        embeddings.charger(self.config.emb_model)

    def search(self, question: str, k: int = 4, tp: str | None = None) -> list[Hit]:
        """Toujours k passages si l'index en a : la recherche ne sait pas dire « rien ne correspond »."""
        vecteur = embeddings.encoder([question], self.config.emb_model)[0]
        return [Hit(round(score, 4), m["source"], m["section"], m["tp"], texte)
                for score, m, texte in self.index.chercher(vecteur, k, tp)]
