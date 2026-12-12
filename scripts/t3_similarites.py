"""T3 : cinq phrases, leurs vecteurs et leurs similarités deux à deux."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.embeddings import encoder  # noqa: E402

PHRASES = [
    "Comment démarrer le serveur MLflow ?",
    "Lancer l'interface de suivi des expériences",
    "Construire une image Docker",
    "docker compose up --build",
    "La recette de la tarte aux pommes",
]

vecteurs = np.array(encoder(PHRASES))
print(f"dimension {vecteurs.shape[1]}, norme {np.linalg.norm(vecteurs[0]):.2f}\n")
for i, phrase in enumerate(PHRASES):
    print(f"{i} : {phrase}")
similarites = vecteurs @ vecteurs.T
print("\n      " + "     ".join(str(i) for i in range(len(PHRASES))))
for i, ligne in enumerate(similarites):
    print(f"{i}  " + "  ".join(f"{x:.2f}" for x in ligne))
