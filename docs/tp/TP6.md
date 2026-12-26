# TP6 : rendre l'application installable, puis la conteneuriser

Deux sujets portent le numéro 6 : le paquet Python (partie A) et Docker (partie B).

---

# Partie A : le paquet installable

## Objectif

Installer l'application hors du dépôt avec `pip`, et l'utiliser par une commande, `sentiment`.

## Ce qui a été fait

- `predict.py` déplacé dans le paquet `sentiment_app` ; l'API n'a plus à modifier le chemin de Python.
- Le chemin du modèle vient d'une variable d'environnement, `SENTIMENT_MODELE`.
- `pyproject.toml` décrit le paquet, ses dépendances et la commande `sentiment`.

```powershell
pip install -e .
sentiment --version
sentiment predict "Livraison rapide, produit conforme, très satisfait"
python -m build --wheel
```

## Résultats

| Essai | Résultat |
| --- | --- |
| `sentiment --version` | `sentiment-app 0.6.0` |
| Avis positif / mots inventés | `POSITIVE 0.777` / `INDETERMINE 0.5162` (modèle du TP2) |
| Contenu de la roue | `api`, `sentiment_app`, `ui` : ni tests, ni données, ni modèle |
| Roue installée ailleurs, sans modèle | « modèle introuvable », code 1 |
| La même, avec `SENTIMENT_MODELE` | `POSITIVE 0.777` |

---

# Partie B : Docker et Compose

**Énoncé** : [TP6_marche_a_suivre_WINDOWS.md](../../TP6_marche_a_suivre_WINDOWS.md) ·
**Rapport complet, avec Q1 à Q5** : [RAPPORT_TP6.md](../RAPPORT_TP6.md)

## Objectif

Lancer l'API et l'interface de la même façon sur n'importe quelle machine, en une commande.

## Ce qui a été fait

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | image de l'API en deux étapes, utilisateur non root, contrôle de santé |
| `etapes/Dockerfile.v1`, `.v2` | versions intermédiaires, gardées pour la comparaison |
| `ui/Dockerfile` | image de l'interface |
| `docker-compose.yml` | `api`, `ui`, et `mlflow` en option (profil `tracking`) |
| `.dockerignore`, `.env.example` | ce qui n'entre pas dans l'image ; les réglages |
| `scripts/smoke_test.py` | test de réception en 9 vérifications |

## Commandes

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait     # http://localhost:8000/docs et http://localhost:8501
python scripts\smoke_test.py
docker compose down
```

## Résultats

| Mesure | Résultat |
| --- | --- |
| Contexte sans / avec `.dockerignore` | 2,74 Go / 3,13 ko |
| Taille des images v1 / v2 / v3 | 738 / 576 / 593 Mo |
| Reconstruction après une modification du code, v1 | 92,8 s |
| La même, version finale | 2,7 à 4,7 s |
| Test de réception | **9/9** |

## À retenir

- **Sans `.dockerignore`, les secrets entrent dans l'image** : `.env` y était lisible.
- Copier la liste des dépendances **avant** le code : sinon tout est réinstallé à chaque modification.
- Les deux étapes n'ont pas réduit l'image : le gain vient de `PIP_NO_CACHE_DIR`.
- Dans un conteneur, écouter sur `0.0.0.0` ; entre conteneurs, s'appeler par le nom du service (`http://api:8000`).
- Le modèle est monté en volume : on le change sans reconstruire l'image.
