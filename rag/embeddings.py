"""Les embeddings (TP7, T3) : un texte devient un vecteur unitaire, calculé sur cette machine."""
from functools import lru_cache
from typing import Any

from rag.config import RagConfig


@lru_cache(maxsize=2)
def charger(nom: str) -> Any:
    """Le modèle d'embedding, chargé une fois par processus."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(nom, device="cpu")


def encoder(textes: list[str], nom: str | None = None) -> list[list[float]]:
    """Vecteurs normalisés : la similarité cosinus est alors un simple produit scalaire."""
    modele = charger(nom or RagConfig.depuis_env().emb_model)
    return modele.encode(textes, normalize_embeddings=True, batch_size=16,
                         show_progress_bar=False).tolist()


def compter_tokens(texte: str, nom: str | None = None) -> int:
    modele = charger(nom or RagConfig.depuis_env().emb_model)
    return len(modele.tokenizer(texte, truncation=False, verbose=False)["input_ids"])


def limite_tokens(nom: str | None = None) -> int:
    """Au-delà, la fin du texte est ignorée par le modèle d'embedding."""
    return int(charger(nom or RagConfig.depuis_env().emb_model).max_seq_length)
