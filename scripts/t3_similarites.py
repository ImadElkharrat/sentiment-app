"""T3 : embeddings et similarités cosinus."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.index import Embedder  # noqa: E402

PHRASES = [
    "Comment démarrer le serveur MLflow ?",
    "Lancer l'interface de suivi des expériences",
    "Construire l'image Docker de l'API",
    "docker compose up --build",
    "Recette de la tarte aux pommes",
]
PHRASES_PERSONNELLES = [
    "Retirer les commentaires HTML avant d'indexer le Markdown.",
    "Supprimer les annotations invisibles lors de l'ingestion du corpus.",
    "Relancer la même ingestion ne crée pas de doublons.",
    "Une citation recopie un extrait du document source.",
    "Comment entretenir un vélo sous la pluie ?",
]

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--personnel", action="store_true", help="Utiliser les phrases de l'exercice")
if parser.parse_args().personnel:
    PHRASES = PHRASES_PERSONNELLES

emb = Embedder()
E = np.array(emb.encode(PHRASES))
print(f"{len(PHRASES)} phrases, vecteurs de dimension {E.shape[1]}, norme de la première : {np.linalg.norm(E[0]):.2f}\n")
np.set_printoptions(precision=2, suppress=True)
print(E @ E.T)
print()
for i, p in enumerate(PHRASES):
    print(f"  {i} : {p}")
