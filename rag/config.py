"""Les réglages du RAG (TP7), lus dans l'environnement ou dans .env."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

RACINE = Path(__file__).resolve().parents[1]
CORPUS = RACINE / "data" / "corpus"


@dataclass(frozen=True)
class RagConfig:
    emb_model: str
    chroma_dir: Path
    seuil: float
    nettoyer: bool

    @classmethod
    def depuis_env(cls) -> "RagConfig":
        dossier = Path(os.getenv("CHROMA_DIR", "data/chroma"))
        return cls(
            emb_model=os.getenv("EMB_MODEL", "ibm-granite/granite-embedding-107m-multilingual"),
            chroma_dir=dossier if dossier.is_absolute() else RACINE / dossier,
            seuil=float(os.getenv("RAG_SEUIL", "0.60")),
            nettoyer=os.getenv("RAG_NETTOYER", "1") != "0",
        )
