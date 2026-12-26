# TP3 : exposer le modèle par une API

**Énoncé** : [TP3-ENONCE.md](../../TP3-ENONCE.md) · **Notes** : [semaine3.md](../semaine3.md)

## Objectif

Rendre le modèle utilisable par n'importe quel programme, par HTTP, avec un contrat clair.

## Ce qui a été fait

| Fichier | Rôle |
| --- | --- |
| `api/schemas.py` | le contrat Pydantic : un texte de 1 à 2000 caractères |
| `api/model.py` | le lien avec `predict()` du TP2 |
| `api/main.py` | les routes, le chargement du modèle au démarrage (`lifespan`) |
| `tests/test_api.py` | six tests, sans serveur à lancer (`TestClient`) |

| Route | Réponse |
| --- | --- |
| `GET /health` | 200 si le modèle est chargé, 503 sinon |
| `POST /predict` | l'étiquette, la confiance et un aperçu du texte |

La CI (GitHub Actions) entraîne elle-même le modèle de démonstration avant de lancer les tests, puisque le
modèle n'est pas dans Git.

## Commandes

```powershell
python src/train.py
uvicorn api.main:app --reload      # puis http://localhost:8000/docs
python -m pytest -q
```

## Résultats (modèle du TP2)

| Essai | Réponse |
| --- | --- |
| « Livraison rapide, produit conforme, très satisfait » | 200, POSITIVE, 0,777 |
| « Produit cassé et service injoignable, à fuir » | 200, NEGATIVE, 0,7465 |
| `{"text": ""}`, `{}`, `{"text": 42}` | 422 dans les trois cas |
| API lancée sans le fichier du modèle | `FileNotFoundError`, l'API ne démarre pas |

Tests : `48 passed`.

## À retenir

- **Pourquoi refuser de démarrer sans modèle ?** Un service qui démarre sans pouvoir prédire a l'air sain et
  trompe tout le monde. L'échec immédiat se voit. Le 503 reste pour un modèle perdu en cours de route.
- **Le texte vide est refusé deux fois**, par Pydantic puis par `predict()` : l'un protège le contrat HTTP,
  l'autre les appels directs depuis Python.
- 422 : la requête est mauvaise. 500 : le serveur est en panne. 503 : le service n'est pas prêt.
