"""Ingestion du corpus (TP7, T4).

  python -m rag.ingest            # ajoute ou met à jour data/corpus/*.md
  python -m rag.ingest --vider    # efface l'index avant (document supprimé, MOTS_MAX modifié)
"""
import argparse
from pathlib import Path

from rag import embeddings
from rag.chunking import Chunk, decouper, nettoyer
from rag.config import CORPUS, RagConfig
from rag.index import Index


def texte_a_encoder(chunk: Chunk) -> str:
    """Le titre de la section précède le passage : il porte souvent le sujet."""
    return f"{chunk.section}\n{chunk.texte}"


def ingerer(corpus: Path, index: Index, config: RagConfig) -> list[tuple[str, int, int]]:
    """Pour chaque document : (nom, nombre de passages, nombre de passages tronqués)."""
    bilan = []
    limite = embeddings.limite_tokens(config.emb_model)
    for fichier in sorted(corpus.glob("*.md")):
        markdown = fichier.read_text(encoding="utf-8")
        chunks = decouper(nettoyer(markdown) if config.nettoyer else markdown, fichier.name)
        textes = [texte_a_encoder(c) for c in chunks]
        tronques = sum(embeddings.compter_tokens(t, config.emb_model) > limite for t in textes)
        index.remplacer(fichier.name, chunks,
                        embeddings.encoder(textes, config.emb_model) if textes else [])
        bilan.append((fichier.name, len(chunks), tronques))
    return bilan


def main() -> int:
    parser = argparse.ArgumentParser(description="Indexer data/corpus")
    parser.add_argument("--vider", action="store_true", help="effacer l'index avant d'ingérer")
    args = parser.parse_args()
    config = RagConfig.depuis_env()
    index = Index(config.chroma_dir)
    if args.vider:
        index.vider()
    if not config.nettoyer:
        print("ATTENTION : RAG_NETTOYER=0, les commentaires HTML sont indexés")
    for nom, nombre, tronques in ingerer(CORPUS, index, config):
        print(f"{nombre:4d} chunks dont {tronques:2d} tronqués  {nom}")
    print(f"total {index.total()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
