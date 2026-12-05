# Semaine 6 : conteneuriser l'application (Docker, Compose)

Wiam MATAT, G1. Mesures faites le 5 décembre 2026 avec Docker 29.8.2, Compose v5.5.1 et Docker Desktop
(moteur WSL 2, 12 processeurs, 3,9 Go de mémoire).

## 1. Ce qui a été construit

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | image de l'API : deux étapes (`builder`, `runtime`), utilisateur `appuser` (uid 10001), `HEALTHCHECK` en Python |
| `etapes/Dockerfile.v1`, `etapes/Dockerfile.v2` | les deux versions intermédiaires, gardées pour la comparaison |
| `ui/Dockerfile` | image de l'interface Streamlit |
| `docker-compose.yml` | `api` + `ui`, et `mlflow` derrière le profil `tracking` |
| `.dockerignore`, `.env.example` | ce qui n'entre pas dans l'image ; les réglages (le vrai `.env` n'est jamais versionné) |
| `requirements-api.txt`, `requirements-ui.txt` | les seules dépendances de chaque image (`requirements.txt` contient tout le semestre, torch compris) |
| `scripts/smoke_test.py`, `tests/test_tp6_conformite.py` | test de bout en bout (9 vérifications), tests de conformité des fichiers (25) |

Le modèle n'entre jamais dans l'image : il est monté en lecture seule (`./models:/models:ro`), et
l'API le trouve par `MODEL_PATH=/models/sentiment.joblib`.

## 2. Taille des images

| Image | Taille disque | Contenu compressé |
| --- | --- | --- |
| `sentiment-api:v1` (naïve : `COPY . .` puis `pip install`) | 738 Mo | 210 Mo |
| `sentiment-api:v2` (couches ordonnées, `PIP_NO_CACHE_DIR`, non root) | 576 Mo | 134 Mo |
| `sentiment-api:v3` (deux étapes, version finale) | 593 Mo | 138 Mo |

Le gain vient surtout de `PIP_NO_CACHE_DIR=1` : la couche `pip install` de la v1 pesait 393 Mo, dont le
cache de pip. Les deux étapes n'apportent rien en taille ici, et la v3 pèse même 17 Mo de plus : toutes
les dépendances sont des roues précompilées, il n'y a donc aucun compilateur à laisser dans l'étape
`builder`, et l'environnement virtuel recopié ajoute pip et setuptools. L'intérêt de la v3 est
ailleurs : l'image servie ne contient ni `requirements-api.txt` ni l'outillage de construction, et
l'étape `builder` deviendrait utile dès qu'une dépendance demanderait `gcc`.

## 3. Le cache des couches

| Construction | Durée |
| --- | --- |
| v1, première construction | 86 s (dont 41,5 s de `pip install`) |
| v1, sans aucun changement | 3,5 s |
| v1, après une ligne ajoutée à `api/main.py` | 92,8 s |
| v2, après une ligne ajoutée à `api/main.py` | 8,5 s |

Dans la v1, `COPY . .` précède `pip install` : modifier n'importe quel fichier invalide la couche de
copie, donc toutes les suivantes, et les dépendances sont réinstallées. Dans la v2, `requirements-api.txt`
est copié et installé d'abord ; le code vient après. Modifier le code ne refait que les couches
`COPY sentiment_app` et `COPY api` : la sortie de construction affiche `CACHED` pour `pip install`.

## 4. Le conteneur à la main, puis Compose

- `docker run -d -p 8000:8000 -v .../models:/models:ro sentiment-api:v2` : état `healthy` en 7 s,
  `/health` répond `OK`, `/predict` classe « Excellent produit je recommande vivement » en `POSITIVE`
  (0,6863). `docker exec api-tp6 id` : `uid=10001(appuser)`, l'API ne tourne pas en root.
- Piège vérifié : avec un dossier de modèle vide, l'API s'arrête au démarrage
  (`FileNotFoundError: modèle introuvable : /models/sentiment.joblib absent`, puis
  `Application startup failed`).
- `docker compose up -d --build --wait` : l'interface ne démarre qu'une fois l'API `healthy`
  (`depends_on: condition: service_healthy`).
- Dans le conteneur `ui`, `API_URL=http://api:8000` : la page joint l'API par le nom du service sur le
  réseau `backend`. Depuis le conteneur, `localhost` désignerait le conteneur `ui` lui-même.
- `docker compose --profile tracking up -d mlflow` : MLflow 3.4.0 répond `OK` sur le port 5000 ; son
  volume nommé `sentiment-app_mlflow-data` survit à `docker compose down` (seul `down -v` le supprime).

## 5. Validation

- `python scripts/smoke_test.py` : **9/9** vérifications réussies.
- `pytest -q tests/test_tp6_conformite.py` : 25 passed.
- `pytest -q` : 149 passed, 1 xfailed avec le modèle du TP2 (`python src/train.py`). Avec le modèle du
  pipeline TP5 dans `models/`, deux tests du TP2 et du TP4 échouent, car ils attendent le modèle du TP2.
- `ruff check .` et `mypy api` : muets.

## 6. Difficultés rencontrées

| Symptôme | Cause | Correction |
| --- | --- | --- |
| `failed to connect to the docker API ... dockerDesktopLinuxEngine` | Docker Desktop arrêté | le lancer |
| `Docker Desktop is unable to start` | ses données étaient réglées sur `E:\DockerDesktop`, lecteur débranché (`mkdir E:\DockerDesktop: The system cannot find the path specified`) | réglage `CustomWslDistroDir` retiré : données sur C: (`%LOCALAPPDATA%\Docker\wsl`) |
| image de 738 Mo | cache de pip conservé dans la couche | `PIP_NO_CACHE_DIR=1` |
| `pip install` refait à chaque modification du code | `COPY . .` avant `pip install` | copier et installer `requirements-api.txt` d'abord |
