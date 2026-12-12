"""L'index des passages (TP7, T4) : ChromaDB, dans un dossier local, sans télémétrie."""
from collections import Counter
from pathlib import Path
from typing import Any

from rag.chunking import Chunk

COLLECTION = "cours"
LOT = 500


class Index:
    def __init__(self, dossier: Path) -> None:
        import chromadb
        from chromadb.config import Settings

        dossier.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(dossier), settings=Settings(anonymized_telemetry=False))
        self._ouvrir()

    def _ouvrir(self) -> None:
        # embedding_function=None : les vecteurs sont toujours calculés par rag.embeddings.
        self._collection: Any = self._client.get_or_create_collection(
            COLLECTION, metadata={"hnsw:space": "cosine"}, embedding_function=None)

    def vider(self) -> None:
        self._client.delete_collection(COLLECTION)
        self._ouvrir()

    def total(self) -> int:
        return int(self._collection.count())

    def sources(self) -> dict[str, int]:
        donnees = self._collection.get(include=["metadatas"])["metadatas"] or []
        return dict(sorted(Counter(str(m["source"]) for m in donnees).items()))

    def remplacer(self, source: str, chunks: list[Chunk], vecteurs: list[list[float]]) -> None:
        """Insère ou met à jour les passages d'un document, et retire ceux qui n'existent plus."""
        for i in range(0, len(chunks), LOT):
            lot = chunks[i:i + LOT]
            self._collection.upsert(
                ids=[c.id for c in lot], embeddings=vecteurs[i:i + LOT],
                documents=[c.texte for c in lot],
                metadatas=[{"source": c.source, "tp": c.tp, "section": c.section} for c in lot])
        presents = set(self._collection.get(where={"source": source}, include=[])["ids"])
        if perimes := sorted(presents - {c.id for c in chunks}):
            self._collection.delete(ids=perimes)

    def chercher(self, vecteur: list[float], k: int, tp: str | None) -> list[tuple[float, dict, str]]:
        if not self.total():
            return []
        r = self._collection.query(
            query_embeddings=[vecteur], n_results=k, where={"tp": tp} if tp else None,
            include=["distances", "metadatas", "documents"])
        return [(1 - float(d), dict(m), str(t))
                for d, m, t in zip(r["distances"][0], r["metadatas"][0], r["documents"][0], strict=True)]
