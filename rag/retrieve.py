"""Recherche des passages les plus proches d'une question."""
from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from chromadb.api.types import Where

from rag.index import Embedder, get_collection


@dataclass
class Hit:
    texte: str
    source: str
    section: str
    tp: str
    score: float          # similarité cosinus, 1 = identique


class Retriever:
    def __init__(self, emb: Embedder | None = None, col=None) -> None:
        self.emb = emb or Embedder()
        self.col = col if col is not None else get_collection()

    def search(self, question: str, k: int = 4, tp: str | None = None) -> list[Hit]:
        where: Where | None = {"tp": tp} if tp else None
        res = self.col.query(query_embeddings=self.emb.encode([question]), n_results=k, where=where)
        documents, metadonnees, distances = res["documents"], res["metadatas"], res["distances"]
        if documents is None or metadonnees is None or distances is None:
            raise RuntimeError("Résultat ChromaDB incomplet")
        hits = []
        for doc, meta, dist in zip(documents[0], metadonnees[0], distances[0], strict=True):
            hits.append(Hit(
                doc, cast(str, meta["source"]), cast(str, meta["section"]),
                cast(str, meta["tp"]), score=1.0 - dist,
            ))
        return hits
