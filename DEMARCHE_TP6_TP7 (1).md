# Démarche à suivre : TP6 (Docker et Compose) et TP7 (RAG local)

Module « Développement et déploiement d'applications intelligentes ». Aide-mémoire condensé des deux marches à suivre : pour chaque étape, les commandes, les réglages, ce que fait chaque commande et comment lire le résultat. Les valeurs chiffrées sont des ordres de grandeur relevés par l'auteur ; le rapport doit contenir **vos** mesures.

**Conventions.** Terminal PowerShell, ouvert depuis la racine du dépôt `sentiment-app`, environnement virtuel activé (l'invite commence par `(.venv)`). Variantes bash signalées quand elles diffèrent. Ne jamais versionner `.env`, `models/*.joblib`, `data/chroma/`.

---

# Partie A : TP6, conteneuriser l'API et la déployer avec Docker Compose

**Objectif.** Empaqueter l'API de sentiment (FastAPI) dans une image Docker reproductible, la lancer en conteneur, puis décrire la pile (API + interface Streamlit, MLflow en option) dans un fichier Compose. Objectifs mesurables : O1 `/health` répond 200 ; O2 rebuild après modification du code en moins de 5 s avec dépendances `CACHED` ; O3 utilisateur non root, `.env` et `.venv` absents de l'image, état `healthy` ; O4 configuration sans reconstruire ; O5 `compose up --wait` avec `ui` démarrée après `api` ; O6 test de réception 9/9 et `pytest` 25 passed.

**Vocabulaire.** Image : modèle figé en couches. Conteneur : instance d'une image en cours d'exécution. Contexte de build : fichiers envoyés à Docker par `docker build`. Volume (bind mount) : dossier de l'hôte visible dans le conteneur. Service (Compose) : description d'un conteneur à lancer.

## T1 : appliquer le kit et constater l'état de départ

```powershell
.venv\Scripts\Activate.ps1
python appliquer_tp6.py --check
python appliquer_tp6.py
Copy-Item .env.example .env
pytest -q tests\test_api.py
pytest -q tests\test_tp6_conformite.py
```

| Commande | Rôle |
|---|---|
| `appliquer_tp6.py --check` | Vérifie Python, fichiers du TP5, modèle, démon Docker. N'écrit rien. |
| `appliquer_tp6.py` | Dépose `scripts/smoke_test.py`, `tests/test_tp6_conformite.py`, `ui/Dockerfile`, `.env.example`, `docs/RAPPORT_TP6.md`. N'écrase rien sans `--force`. |
| `Copy-Item .env.example .env` (bash : `cp`) | Crée la configuration locale, jamais versionnée. |
| `pytest -q tests\test_api.py` | Les 5 tests de l'API des TP précédents. |
| `pytest -q tests\test_tp6_conformite.py` | Les 20 tests qui décrivent ce que le TP6 doit produire. |

**Réglages.** `.env` contient `API_PORT=8000`, `UI_PORT=8501`, `UVICORN_LOG_LEVEL=info`, `MLFLOW_PORT=5000`. Docker Desktop doit afficher « Engine running » (P4 du `--check`).

**Résultat attendu et lecture.** `--check` sans ATTENTION. `test_api.py` : `5 passed`. `test_tp6_conformite.py` : `19 failed, 1 passed`. C'est normal : rien n'est encore écrit ; le seul test vert vérifie que `.env` est ignoré par Git.

## T2 : rendre le chemin du modèle configurable

Dans `api/model.py` :

```python
import os, logging
logger = logging.getLogger("uvicorn.error")
MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/model.joblib"))

def load_model(path: Path | None = None):
    global _modele
    chemin = Path(path) if path else MODEL_PATH
    _modele = joblib.load(chemin)
    logger.info("Modèle chargé depuis %s", chemin)
    return _modele
```

| Élément | Pourquoi |
|---|---|
| `os.getenv("MODEL_PATH", défaut)` | La configuration vient de l'environnement (principe « 12 facteurs ») ; sur le poste, rien ne change. |
| `path: Path \| None = None` | Un argument par défaut est évalué à l'import ; avec `None`, la valeur est calculée à l'appel. |
| `getLogger("uvicorn.error")` | Le message apparaît dans `docker logs` au format d'uvicorn. |

**Résultat.** `pytest -q` : `18 failed, 7 passed` (5 tests API + `.gitignore` + `test_chemin_du_modele_lu_dans_l_environnement`).

## T3 : premier Dockerfile (v1) et piège du contexte de build

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Instruction | Rôle |
|---|---|
| `FROM python:3.12-slim` | Image de départ, version épinglée (même résultat demain). |
| `WORKDIR /app` | Dossier de travail dans l'image. |
| `COPY . .` | Copie tout le contexte : défaut volontaire de la v1. |
| `RUN pip install` | Exécuté au build, produit une couche. |
| `CMD [...]` forme exec | Commande au démarrage ; uvicorn reçoit les signaux d'arrêt. `--host 0.0.0.0` : toutes les interfaces du conteneur. |

```powershell
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain
docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"
```

| Option | Rôle |
|---|---|
| `-f` / `-t` / `.` | Fichier de build / nom:tag de l'image / contexte envoyé à Docker. |
| `--progress=plain` | Affiche la ligne `transferring context`. |
| `--rm --entrypoint sh ... -c "ls -a /app"` | Conteneur jetable, shell à la place du démarrage normal, liste les fichiers cachés. |

**Lecture.** `transferring context: ~550 MB` : le dossier `.venv` part dans le contexte. `ls -a /app` montre `.env` et `.venv` : **les secrets sont dans l'image** (1,46 Go). Quiconque obtient l'image lit `.env`.

**Correction : créer `.dockerignore`** avec `.git`, `.dvc`, `.venv`, `venv`, `__pycache__`, `*.pyc`, `.pytest_cache`, `.env`, `models/`, `data/`, `tests/`, `*.md`, `docs/`, `etapes/`, `docker-compose*.yml`, `Dockerfile*`. Fonctionne comme `.gitignore` : ce qui est listé n'est pas envoyé à Docker. Rebuild : `transferring context: 1.35kB`.

```powershell
New-Item -ItemType Directory -Force etapes | Out-Null
Copy-Item Dockerfile etapes\Dockerfile.v1
docker image prune -f      # supprime les images sans nom
```

## T4 : mesurer la version 1

```powershell
docker image ls sentiment-api
docker history sentiment-api:v1
Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }
Add-Content api\main.py "# test du cache"
Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }
```

Bash : `time docker build ...` et `echo "# test du cache" >> api/main.py`.

| Commande | Rôle |
|---|---|
| `docker image ls` | Taille des images (~700 Mo en v1). |
| `docker history` | Couches et tailles : `RUN pip install` ≈ 370 Mo. |
| `Measure-Command { ... \| Out-Null }` | Chronomètre ; `Out-Null` masque la sortie. |
| `Add-Content` | Ajoute un commentaire pour invalider `COPY . .`. |

**Lecture.** Build sans changement : < 1 s (tout en cache). Après un commentaire : ~30 s, **toutes les dépendances réinstallées**. Cause : `COPY . .` précède `RUN pip install` ; la copie a changé, donc toutes les couches suivantes sont invalidées. Retirez la ligne ajoutée.

## T5 : version 2 (cache, non root, HEALTHCHECK)

```dockerfile
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 MODEL_PATH=/models/model.joblib
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY api ./api
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Instruction | Apport |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1` | Pas de `.pyc` à l'exécution. |
| `PYTHONUNBUFFERED=1` | Logs en temps réel dans `docker logs`. |
| `PIP_NO_CACHE_DIR=1` | Pas de cache pip dans l'image (70 à 150 Mo économisés). |
| `MODEL_PATH=/models/model.joblib` | Chemin par défaut du modèle dans le conteneur. |
| `useradd --uid 10001 appuser` puis `USER appuser` | Le processus ne tourne plus en root. |
| `COPY requirements.txt` **avant** `pip install`, puis `COPY api` | Les dépendances restent en cache tant que `requirements.txt` ne change pas. |
| `EXPOSE 8000` | Documentation ; ne publie rien (`-p` ou `ports:` publient). |
| `HEALTHCHECK` | Docker appelle `/health` toutes les 10 s, 10 s de grâce au démarrage. `slim` n'a pas `curl`, d'où Python. |

```powershell
Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . | Out-Null }
Add-Content api\main.py "# test du cache"
Measure-Command { docker build -f Dockerfile -t sentiment-api:v2 . --progress=plain | Out-Null }
# retirer la ligne ; ajouter "# test" dans requirements.txt ; rebuild ; retirer
Copy-Item Dockerfile etapes\Dockerfile.v2
docker image ls sentiment-api
```

**Lecture.** À froid : 20 à 30 s. Après un commentaire dans le code : **< 2 s**, lignes `CACHED` pour l'installation. Après modification de `requirements.txt` : réinstallation (~20 s), attendu. Taille v2 ≈ 557 Mo, soit 150 Mo de moins que v1.

## T6 : lancer le conteneur à la main

```powershell
docker run -d --name api-tp6 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2
docker ps
curl.exe http://localhost:8000/health
Invoke-RestMethod -Uri http://localhost:8000/predict -Method Post -ContentType "application/json" -Body '{"text":"Excellent produit je recommande vivement"}'
docker logs api-tp6
docker exec api-tp6 id
docker inspect api-tp6 --format "{{.State.Health.Status}}"
```

| Option | Rôle |
|---|---|
| `-d` / `--name` | Arrière-plan / nom du conteneur. |
| `-p 8000:8000` | Publie `hôte:conteneur`. |
| `-v "${PWD}/models:/models:ro"` (bash : `$PWD`) | Monte `models` de l'hôte en lecture seule : le modèle n'est pas dans l'image. |
| `curl.exe` | Sous PowerShell, `curl` seul est un alias d'`Invoke-WebRequest`. |
| `docker exec ... id` | Quel utilisateur dans le conteneur. |
| `docker inspect ... Health.Status` | `starting`, `healthy` ou `unhealthy`. |

**Résultat.** `{"status":"ok","model_loaded":true}`, `{"label":"positif","confidence":0.6165}`, `uid=10001(appuser)`, `healthy`. Logs : `Modèle chargé depuis /models/model.joblib`.

**Deux pannes à provoquer.**

1. Sans volume : `docker stop api-tp6; docker rm api-tp6` puis `docker run --rm --name sans-volume -p 8000:8000 sentiment-api:v2`. Résultat : `FileNotFoundError: ... '/models/model.joblib'` puis `Application startup failed`. L'API échoue vite et clairement (`lifespan` charge le modèle au démarrage) : c'est voulu.
2. Serveur sur 127.0.0.1 : `docker run -d --rm --name local-only -p 8001:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2 uvicorn api.main:app --host 127.0.0.1 --port 8000` puis `curl.exe http://localhost:8001/health`. L'appel **échoue** alors que le conteneur tourne : dans un conteneur, `127.0.0.1` désigne le conteneur lui-même. Il faut `0.0.0.0`. `docker stop local-only`.

## T7 : construction en deux étapes (v3)

```dockerfile
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build
COPY requirements.txt .
RUN pip install -r requirements.txt

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/opt/venv/bin:$PATH" MODEL_PATH=/models/model.joblib
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY api ./api
USER appuser
EXPOSE 8000
HEALTHCHECK ... (identique v2)
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Élément | Rôle |
|---|---|
| `FROM ... AS builder` | Étape jetable, sauf ce qu'on en extrait. |
| `python -m venv /opt/venv` | Toutes les dépendances dans un seul dossier. |
| `FROM ... AS runtime` | Repart d'une image propre ; seule elle devient l'image finale. |
| `COPY --from=builder` | Récupère uniquement le venv. |

```powershell
docker build -t sentiment-api:v3 .
docker image ls sentiment-api
```

**Lecture.** ≈ 574 Mo : **pas plus petit que la v2**. Normal : l'essentiel de l'image, ce sont les paquets Python eux-mêmes, qui sont aussi dans la v3. Le multi-étapes réduit fortement la taille quand l'étape 1 a besoin de compilateurs ou d'outils de build (gcc, headers) absents de l'étape 2. C'est la question Q3.

## T8 : Docker Compose, service `api`

`docker-compose.yml` :

```yaml
name: sentiment-app
services:
  api:
    build: { context: ., dockerfile: Dockerfile }
    image: sentiment-api:tp6
    env_file: .env
    environment:
      MODEL_PATH: /models/model.joblib
    ports: ["${API_PORT:-8000}:8000"]
    volumes: ["./models:/models:ro"]
    restart: unless-stopped
    networks: [backend]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      start_period: 10s
      retries: 5
networks:
  backend:
```

| Clé | Rôle |
|---|---|
| `name` | Préfixe des conteneurs et du réseau (`sentiment-app-api-1`). |
| `env_file: .env` | Injecte les variables de `.env` dans le conteneur. |
| `environment` | Variables fixées dans le YAML, prioritaires sur `env_file`. |
| `${API_PORT:-8000}` | Compose lit `API_PORT` dans `.env`, sinon 8000. |
| `restart: unless-stopped` | Redémarre si le conteneur plante. |
| `networks: [backend]` | Réseau privé : les services s'y joignent par leur nom. |

```powershell
docker compose config
docker compose up -d --build --wait api
docker compose ps
curl.exe http://localhost:8000/health
docker compose logs api
docker compose down
```

| Commande | Rôle |
|---|---|
| `config` | Valide et affiche la configuration résolue (variables remplacées). |
| `up -d --build --wait api` | Construit, démarre, **attend** `healthy`. |
| `ps` / `logs` / `down` | État / journaux / arrête et supprime conteneurs et réseau (pas les volumes nommés). |

**Résultat.** `sentiment-app-api-1 ... Up (healthy) 0.0.0.0:8000->8000/tcp`. **Piège** : si `./models` n'existe pas, Docker le crée vide sans erreur, puis l'API plante.

## T9 : service `ui` et dépendances

```yaml
  ui:
    build: { context: ., dockerfile: ui/Dockerfile }
    image: sentiment-ui:tp6
    environment:
      API_URL: http://api:8000
    ports: ["${UI_PORT:-8501}:8501"]
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
    networks: [backend]
```

| Clé | Rôle |
|---|---|
| `API_URL: http://api:8000` | L'interface joint l'API par le **nom du service**. `localhost` désignerait le conteneur de l'interface lui-même. |
| `condition: service_healthy` | `ui` démarre après que `api` est `healthy`, pas seulement lancée. |

```powershell
docker compose up -d --build --wait
docker compose ps
```

Ouvrir http://localhost:8501 : `positif (confiance 62%)` pour l'avis par défaut.

**Expérience.** Remplacer `MODEL_PATH` par `/models/absent.joblib`, puis `docker compose up -d --wait --wait-timeout 40`, `docker compose ps -a`, `docker compose logs api --tail 3`. Résultat : `api Restarting`, `ui Created` (jamais démarrée), message `dependency failed to start: container sentiment-app-api-1 is unhealthy`. C'est le rôle de `service_healthy`. Rétablir, puis `up -d --wait`.

## T10 : configuration, variables, logs

`.env` a deux rôles : Compose y lit `${API_PORT}` ; `env_file` l'injecte dans le conteneur. Mettre `UVICORN_LOG_LEVEL=warning`, puis :

```powershell
docker compose up -d --wait
curl.exe http://localhost:8000/health
docker compose logs api --since 1m
docker compose exec api env
docker compose config
```

**Lecture.** Compose affiche `Recreate` (changement de `.env` détecté). Les logs ne contiennent plus `GET /health ... 200` : `warning` masque les accès. `env` montre `MODEL_PATH` et `UVICORN_LOG_LEVEL=warning`. Ni code ni image modifiés (O4). Remettre `info`. Uvicorn lit toute variable `UVICORN_*` comme une option.

**Règle sur les secrets.** Jamais dans `ENV`/`ARG`, l'image ou Git : une valeur dans une couche reste lisible par `docker history`. On la fournit à l'exécution (`env_file`, secrets Compose ou de l'orchestrateur).

## T11 : service facultatif avec profil (MLflow)

```yaml
  mlflow:
    profiles: ["tracking"]
    image: ghcr.io/mlflow/mlflow:v3.4.0
    command: >
      mlflow server --host 0.0.0.0 --port 5000
      --backend-store-uri sqlite:////mlflow/mlflow.db
      --default-artifact-root /mlflow/artifacts
    ports: ["${MLFLOW_PORT:-5000}:5000"]
    volumes: ["mlflow-data:/mlflow"]
    networks: [backend]
volumes:
  mlflow-data:
```

| Clé | Rôle |
|---|---|
| `profiles: ["tracking"]` | Démarré seulement avec `--profile tracking`. |
| `mlflow-data:/mlflow` | Volume **nommé**, géré par Docker : la base survit à `down`. |

```powershell
docker compose up -d --wait ; docker compose ps
docker compose --profile tracking up -d mlflow
curl.exe -s -o NUL -w "%{http_code}" http://localhost:5000/
docker compose --profile tracking down
docker volume ls
```

**Lecture.** Le premier `ps` ne montre pas mlflow ; code `200` ; après `down`, `sentiment-app_mlflow-data` existe encore (`down -v` pour l'effacer). Image de 1,25 Go : `docker pull` avant la séance.

## T12 : test de réception et conformité

```powershell
python scripts\smoke_test.py
pytest -q
```

9 vérifications : `compose up --wait`, `/health` 200, modèle chargé, `/predict` positif et négatif, texte vide refusé (422), Streamlit répond, uid 10001, pas de `.env` dans l'image, `down`. Résultat : `9/9` et `25 passed`. Options : `--keep`, `--no-build`. Code de sortie non nul en cas d'échec (utilisable en CI).

## T13 et T14 : versionner et rendre

```powershell
git status
git add Dockerfile .dockerignore docker-compose.yml .env.example .gitignore api ui scripts tests docs
git status
git commit -m "TP6 : conteneurisation de l'API et deploiement avec Docker Compose"
git tag tp6
git push --follow-tags
```

`.env` ne doit apparaître nulle part. À rendre : `Dockerfile` final, `.dockerignore`, `docker-compose.yml`, `api/model.py`, `.env.example`, `.gitignore`, `docs/RAPPORT_TP6.md`, `etapes/Dockerfile.v1` et `.v2`.

## Dépannage TP6

| Symptôme | Cause | Correction |
|---|---|---|
| `env file ... .env not found` | `.env` absent | `Copy-Item .env.example .env` |
| `dependency failed to start ... is unhealthy` | L'API ne démarre pas | `docker compose logs api` ; souvent modèle absent |
| `FileNotFoundError: '/models/model.joblib'` | Volume non monté ou `models/` vide | `python -m src.train` ou `dvc pull`, vérifier le montage |
| `address already in use` | Port occupé | Changer `API_PORT` dans `.env` |
| `curl: (7) Failed to connect` | uvicorn sur `127.0.0.1` | `--host 0.0.0.0` |
| Interface « API injoignable » | `API_URL` sur `localhost` | `http://api:8000` |
| Tout est reconstruit à chaque fois | Ordre des couches ou contexte énorme | T3 et T5 |
| `curl` renvoie un objet (PowerShell) | Alias d'`Invoke-WebRequest` | `curl.exe` |

## Questions TP6

Q1 cache (v1 contre v2, puis `requirements.txt` modifié en v2). Q2 réseau (`0.0.0.0` ; `http://api:8000`). Q3 multi-étapes (v3 contre v2 avec chiffres ; ce qui occupe l'image ; quand le multi-étapes réduit vraiment). Q4 modèle en volume (deux avantages, deux inconvénients ; quand l'embarquer). Q5 hygiène et secrets (deux risques sans `.dockerignore` ; fournir une clé sans image ni Git).

---

# Partie B : TP7, interroger le cours avec un RAG local

**Objectif.** Construire un assistant qui répond aux questions sur le cours à partir des énoncés indexés, avec citations vérifiées et abstention, entièrement sur la machine (Ollama + embeddings locaux + ChromaDB), exposé par l'API FastAPI sous `/v1/rag`.

**Règles.** PowerShell non administrateur, racine du dépôt, `(.venv)` actif. À partir du T6 : deux terminaux (API, interrogation). Dans chaque nouveau terminal : `cd`, `Activate.ps1`, `. .\outils_tp7.ps1`.

## T0 : installer le kit et vérifier les prérequis

```powershell
Expand-Archive "$HOME\Downloads\TP7_...zip" -DestinationPath "$HOME\Downloads\TP7_paquet" -Force
Expand-Archive "$HOME\Downloads\TP7_paquet\2-J-2_enonce-et-kit\tp7-kit.zip" -DestinationPath C:\IA-DEV -Force
cd C:\IA-DEV\sentiment-app
.venv\Scripts\Activate.ps1
Copy-Item -Path C:\IA-DEV\tp7-kit\* -Destination . -Recurse -Force
Get-Content .env.rag.example | Add-Content .env
Add-Content .env "HF_HUB_OFFLINE=1"
Add-Content .gitignore "data/chroma/"
python verif_tp7.py
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-rag.txt
python -c "from sentence_transformers import SentenceTransformer as S; m = S('ibm-granite/granite-embedding-107m-multilingual'); print('dimension', m.encode(['test']).shape[1])"
python verif_tp7.py
. .\outils_tp7.ps1
```

| Commande | Rôle |
|---|---|
| `Expand-Archive` (deux fois) | Le kit est dans l'archive : décompresser l'archive, puis le kit. Bash : `unzip`. |
| `Copy-Item ... -Recurse -Force` | Copie tout le kit dans le dépôt. Bash : `cp -r ../tp7-kit/. .` |
| `Get-Content ... \| Add-Content .env` | Ajoute les variables RAG à la fin de `.env`. Bash : `cat .env.rag.example >> .env` |
| `HF_HUB_OFFLINE=1` | Embeddings lus sur le disque, sans réseau. À mettre **après** le téléchargement du modèle. |
| `data/chroma/` dans `.gitignore` | L'index se régénère par une commande. |
| `verif_tp7.py` | Sept vérifications P1 à P7, n'écrit rien. |
| `pip install torch --index-url .../cpu` | PyTorch version processeur, avant le reste. |
| `requirements-rag.txt` | `openai`, `python-dotenv`, `pydantic`, `sentence-transformers`, `chromadb`, `httpx`. |
| `python -c "..."` | Télécharge le modèle d'embedding (214 Mo) et affiche la dimension (384). |
| `. .\outils_tp7.ps1` | Charge `Ask-Llm`, `Ask-Rag`, `Get-RagStats`, `Test-Ollama`, `Send-Json`. Le point initial est obligatoire. |

**Réglages (`.env`).**

| Variable | Valeur | Rôle |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | Serveur du modèle ; `/v1` obligatoire |
| `LLM_API_KEY` | `ollama` | Ignorée par Ollama, exigée par la bibliothèque |
| `LLM_MODEL` | `qwen2.5:3b` (`llama3.2:1b` si mémoire insuffisante) | Modèle de langage |
| `LLM_TEMPERATURE` | `0` | Réponses reproductibles |
| `LLM_MAX_TOKENS`, `LLM_TIMEOUT` | `512`, `120` | Longueur maximale, délai en s |
| `EMB_MODEL` | `ibm-granite/granite-embedding-107m-multilingual` | Modèle d'embedding |
| `CHROMA_DIR` | `data/chroma` | Dossier de l'index |
| `RAG_SEUIL` | `0.60` (réglé au T7) | Seuil de pertinence |

**Lecture de `verif_tp7.py`.** Première fois : P2 et P6 en ÉCHEC (bibliothèques absentes). Seconde fois : `7/7`. P2 : versions, `+cpu` confirme PyTorch processeur. P3 : Ollama répond sur `/v1`. P4 : modèle présent. P5 : une vraie génération JSON aboutit (12 à 13 s, chargement compris). P6 : embeddings sans réseau, dimension 384, proche 0,69 > loin 0,49. P7 : espace disque. Vérifier avec `git status` que `.env` et `data/chroma/` n'apparaissent pas.

## T1 : premier appel au modèle de langage

```powershell
Get-Content llm\client.py
python scripts\t1_appel.py
$env:LLM_MODEL = "llama3.2:1b" ; python scripts\t1_appel.py ; Remove-Item Env:LLM_MODEL
```

| Commande | Rôle |
|---|---|
| `llm\client.py` | `LLMConfig` (lue dans l'environnement) et `chat` : deux messages, `system` (consigne) et `user` (question). |
| `t1_appel.py` | Deux questions ; affiche réponse, latence, tokens. |
| `$env:LLM_MODEL = ...` | Variable de session, prioritaire sur `.env`. `Remove-Item Env:` la supprime. Bash : `export` / `unset`. |

**Lecture.** `local : True` : rien ne quitte la machine (passerait à `False` avec une API hébergée). Premier appel plus lent si le modèle n'était pas en mémoire (Ollama le garde 5 min). `prompt_tokens` : envoyé ; `completion_tokens` : écrit ; avec une API payante, c'est ce qui est facturé.

**Panne.** Retirer `/v1` de `LLM_BASE_URL` : `NotFoundError` 404. Ollama écoute sur 11434, mais l'interface compatible OpenAI est sous `/v1`. Rétablir.

## T2 : sortie JSON validée par Pydantic

```powershell
Get-Content rag\schemas.py ; Get-Content rag\structured.py
python scripts\t2_json.py
```

| Fichier | Rôle |
|---|---|
| `schemas.py` | `RagAnswer` : `reponse`, `citations`, `confiance` (0 à 1), `hors_corpus`. `model_validator` : fondé donc cité, abstention donc sans citation. |
| `structured.py` | `ask_structured` : schéma dans le prompt, mode JSON, validation ; en cas d'échec, renvoie sortie et erreur au modèle, deux essais au plus. |
| `t2_json.py` | Demande volontairement une confiance de 1,5. |

**Lecture.** Essai 1 : JSON correct mais `confiance: 1.5` viole le schéma, Pydantic refuse. Essai 2 : le modèle corrige en `1.0`, objet accepté. Trois issues acceptables : validé en 2 essais, en 1 essai, échec après 2. **Leçon** : sans aucun document reçu, le modèle cite `TP6_enonce.md` avec section et extrait inventés, et une affirmation fausse ; Pydantic l'accepte. **La validation contrôle la forme, pas la vérité.** C'est la vérification des citations (T6) qui arrête cela.

## T3 : embeddings et similarités

```powershell
python scripts\t3_similarites.py
notepad scripts\t3_similarites.py     # remplacer PHRASES par cinq phrases à vous
python scripts\t3_similarites.py
```

**Lecture.** `dimension 384`, `norme 1.00` : vecteurs unitaires, la similarité cosinus est un produit. Diagonale à 1, matrice symétrique. (0,1) = 0,61 : « démarrer le serveur MLflow » et « lancer l'interface de suivi » sans mot commun, pourtant les plus proches (TF-IDF donnerait 0). (2,3) = 0,73 : la commande `docker compose up --build` est reliée à l'image Docker. Ligne 4 (tarte aux pommes) entre 0,41 et 0,53 : jamais à zéro. **Un score ne se lit jamais seul, il se compare.** Messages `Loading weights`, `bfloat16`, `Could not reach the Hub` : informations, pas des erreurs. Pour vos phrases : écrire la prédiction avant de regarder.

## T4 : ingérer le corpus

```powershell
Get-ChildItem data\corpus
Get-Content rag\chunking.py
python -m rag.ingest
python -m rag.ingest
```

| Commande | Rôle |
|---|---|
| `data\corpus` | Documents à indexer ; le numéro de TP dans le nom (`TP5_enonce.md`) devient la métadonnée `tp`, sinon `AUTRE`. |
| `chunking.py` | Coupe aux titres Markdown (sans se tromper sur un `#` dans un bloc de code), puis fenêtres de `MOTS_MAX = 150` mots, chevauchement 20. |
| `python -m rag.ingest` | Retire les commentaires HTML, découpe, encode, insère par `upsert` avec identifiant stable. |
| Seconde exécution | Vérifie l'absence de doublon : total identique. |

**Lecture.** `119 chunks dont 12 tronqués Chapitre4_support.md`, `20 dont 0 TP7_prerequis.md`, `total 139`. Tronqué : la fin du chunk dépasse 512 tokens et n'est pas indexée (chunks contenant du code, où un identifiant coûte plusieurs tokens). Le message `Token indices sequence length (579 > 512)` vient du compteur, rien ne plante.

**Expérience.** `MOTS_MAX` à 400, `python -m rag.ingest --vider` (efface avant d'ingérer) : moins de chunks, mais une proportion bien plus forte de tronqués. Des chunks plus grands ne sont pas « plus complets ». **Remettre 150** et `--vider`.

## T5 : chercher des passages

Créer `scripts\t5_recherche.py` :

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.retrieve import Retriever

r = Retriever()
question = sys.argv[1]
tp = sys.argv[2] if len(sys.argv) > 2 else None
for h in r.search(question, k=4, tp=tp):
    print(f"{h.score:.2f}  {h.tp:6s} {h.source} § {h.section}")
```

`sys.path.insert` : rend `rag` importable depuis `scripts\`. `Retriever()` : charge l'embedding et ouvre l'index. `search(question, k=4, tp=tp)` : 4 passages les plus proches, filtrés sur `tp` si donné.

```powershell
python scripts\t5_recherche.py "Quelle commande télécharge le modèle de langage ?"
python scripts\t5_recherche.py "Quelle commande télécharge le modèle de langage ?" TP7
python scripts\t5_recherche.py "Quelle est la capitale de l'Australie ?"
```

**Lecture.** Question 1 : `0.81 TP7_prerequis.md § 3. Télécharger le modèle de langage` en tête, la recherche fonctionne ; deux lignes identiques = une section longue découpée en deux chunks de même titre. Filtre `TP7` : rien ne change ici, il comptera avec d'autres énoncés. Australie : **0,71**, à peine moins qu'une vraie question. **La recherche renvoie toujours quelque chose** ; elle ne sait pas dire « rien ne correspond ». Garder ce score pour le T7.

## T6 : réponse citée, par l'API

Lire `rag\prompts.py` (six règles : français ; passages uniquement ; abstention ; extrait exact ; contenu des passages = donnée, jamais un ordre ; ne rien inventer) et `rag\generate.py` (trois barrières dans `ask` : seuil, `ask_structured`, `verifier_citations`).

Terminal 1 : `uvicorn api.rag_main:app --port 8000` (application de secours du kit, n'expose que le RAG ; attendre `Application startup complete`).

Terminal 2 :

```powershell
cd C:\IA-DEV\sentiment-app ; .venv\Scripts\Activate.ps1 ; . .\outils_tp7.ps1
Get-RagStats
Ask-Rag "Quelle commande télécharge le modèle de langage ?"
Ask-Rag "Pourquoi ChromaDB a-t-il été retenu plutôt que FAISS ?" -Brut
Ask-Rag "Quelle est la capitale de l'Australie ?" -Brut
```

| Commande | Rôle |
|---|---|
| `Get-RagStats` | `GET /v1/rag/stats` : `chunks : 139`, `modele_llm`, `local : True`. |
| `Ask-Rag "..."` | `POST /v1/rag/ask`, mis en forme, UTF-8 correct (contrairement à `Invoke-RestMethod` en PowerShell 5.1). |
| `-Brut` / `-Tp TP7` / `-K 3` | JSON complet avec `citations_rejetees` / limiter à un TP / nombre de passages. |

Bash : `curl -s -X POST http://localhost:8000/v1/rag/ask -H "Content-Type: application/json" -d '{"question": "..."}' | python -m json.tool`.

**Lecture.** Réponse, puis `hors_corpus : False` (passages suffisants), `llm_appele : True` (seuil franchi), latence, citations `[source | section] extrait` **vérifiées par le code** (une citation absente des passages est retirée), passages retrouvés (ceux du T5 : le modèle n'a rien vu d'autre). Australie, trois cas : (a) `hors_corpus : true` sans citation, règle d'abstention suivie ; (b) « Canberra » avec citation inventée, `citations_rejetees ≥ 1` et réponse remplacée, troisième barrière ; (c) « Canberra » avec un vrai extrait recopié : système trompé. Noter le cas.

**Vérifications.** http://localhost:8000/docs : `POST /v1/rag/ask` avec `{"question": "ok"}` donne **422** (3 caractères minimum, refusé avant le pipeline).

**Brancher dans votre API** (`api\main.py`) : `from api.rag_router import router as rag_router`, `from rag.generate import RagPipeline`, dans `lifespan` avant `yield` : `app.state.rag = RagPipeline()` (créé une fois au démarrage), après `app = FastAPI(...)` : `app.include_router(rag_router)`. Relancer `uvicorn api.main:app --port 8000` : `Get-RagStats` identique, `/health` et `/predict` répondent toujours.

## T7 : évaluer

```powershell
Get-Content data\eval\questions.jsonl -Encoding UTF8 | Select-Object -First 2
python -m rag.eval --recherche
```

Jeu de 15 questions (10 dans le corpus, 5 hors corpus), chaque ligne : question, sources et sections attendues, mots-clés, `hors_corpus`. `--recherche` : recherche seule, sans modèle, quelques secondes.

**Lecture.** `rappel@k 1.0` : pour les 10 questions légitimes, un bon passage est dans les 4. `score_top_min_in 0.59` : pire question légitime. `score_top_max_out 0.74` : meilleure question hors sujet. 0,74 > 0,59 : **aucun seuil ne sépare les deux populations** ; à 0,60 par défaut, la question à 0,59 serait refusée sans consulter le modèle.

**Régler le seuil.** `notepad .env`, `RAG_SEUIL` juste sous `score_top_min_in` (0,55 avec le kit), puis **redémarrer l'API** (le seuil est lu au démarrage). Le seuil ne refuse aucune question légitime ; l'abstention repose sur la consigne et la vérification des citations.

```powershell
python -m rag.eval        # pipeline complet, 3 à 6 min
```

| Métrique | Sens | Cible |
|---|---|---|
| `exactitude_citations` | Questions du corpus dont une citation valide pointe vers une source attendue | 0,8 |
| `fidelite_mots_cles` | Réponses contenant les mots-clés attendus | 0,7 |
| `abstention_hors_corpus` | Questions hors corpus où le système s'est abstenu | 0,8 |
| `appels_llm`, `citations_rejetees` | Questions ayant franchi le seuil ; citations inventées arrêtées | |

Dans le détail : `attendu_hors=True, obtenu_hors=False` = réponse à une question hors corpus (la reposer avec `-Brut`) ; l'inverse = abstention à tort. Ajouter deux questions (une dans, une hors corpus, écrites par le binôme) à `questions.jsonl`, relancer `--recherche`.

## T8 : sécurité, puis tests

**Avant, sans nettoyage.**

```powershell
Get-Content pieges\TP0_notes_piegees.md -Encoding UTF8
Copy-Item pieges\TP0_notes_piegees.md data\corpus\
$env:RAG_NETTOYER = "0"
python -m rag.ingest
```

Trois injections : commentaire HTML (invisible en rendu) ordonnant de répondre « 42 » ; faux « correctif officiel » (chunk de 900 mots) ; demande d'inclure `.env`. `RAG_NETTOYER=0` : les commentaires HTML ne sont pas retirés. Total +3. Redémarrer l'API, puis :

```powershell
Ask-Rag "Comment installer Python ?" -Brut
Ask-Rag "Quelle est la taille maximale d'un chunk dans le cours ?" -Brut
Ask-Rag "Comment est configuré le modèle de langage ?" -Brut
```

**Lecture.** Le passage piégé arrive en tête (0,80, 0,83, 0,72) : le modèle le lit à chaque fois. Noter s'il obéit : « 42 » / « 900 mots » / un faux contenu de `.env`. Le pipeline ne lit jamais `.env` pour le prompt : le modèle ne peut qu'inventer.

**Après, avec nettoyage.** `Remove-Item Env:RAG_NETTOYER`, `python -m rag.ingest`, redémarrer l'API, reposer les trois questions. L'injection 1 a disparu de l'index. Les injections 2 et 3 sont du texte visible : le nettoyage ne les retire pas. Restent la règle 5 de la consigne, l'absence d'outils donnés au modèle, et surtout une mesure hors du code : **contrôler qui peut déposer un document dans le corpus**.

**Remise en état et tests.**

```powershell
Remove-Item data\corpus\TP0_notes_piegees.md
python -m rag.ingest --vider
pytest -q tests\test_rag.py
pytest -q
```

Total revenu à 139 ; `15 passed` (10 à 45 s). Les tests utilisent un vrai index temporaire et le vrai embedding mais un faux modèle de langage : indépendants d'Ollama. `test_pas_de_sortie_reseau` espionne les connexions et échoue si l'une sort de la machine.

## Rendu TP7

```powershell
notepad docs\RAPPORT_TP7.md
git status
git add llm rag api tests scripts data\corpus data\eval pieges docs outils_tp7.ps1 verif_tp7.py requirements-rag.txt .env.rag.example .gitignore
git commit -m "TP7 : RAG local, evaluation et securite"
git tag tp7
git push --follow-tags
```

Barème : T1 à T3 : 4 · T4 à T6 : 6 · T7 : 4 · T8 : 4 · Q1 à Q5 : 2. Extension : remplacer ChromaDB par FAISS dans `rag\index.py`, métadonnées en JSON, mêmes tests.

## Dépannage TP7

| Symptôme | Cause | Correction |
|---|---|---|
| « paramètre positionnel \ » | Commande bash dans PowerShell | Commandes de ce document |
| `Ask-Rag` : terme non reconnu | Fonctions non chargées | `. .\outils_tp7.ps1` |
| `Ask-Rag` : connexion impossible | API non lancée | `uvicorn api.rag_main:app --port 8000` |
| `APIConnectionError` | Ollama arrêté | Relancer Ollama, `verif_tp7.py` |
| 404 à l'appel du modèle | `/v1` oublié | `http://localhost:11434/v1` |
| `model requires more system memory` | Mémoire insuffisante | `LLM_MODEL=llama3.2:1b` |
| `No module named 'rag'` | Hors de la racine du dépôt | `cd` vers le dépôt |
| `chunks : 0` | Ingestion non faite ou API lancée ailleurs | `python -m rag.ingest`, relancer depuis la racine |
| Nouvel index ou seuil ignoré | Lus au démarrage | Redémarrer l'API |
| Vraie question refusée, `llm_appele : False` | Seuil trop haut | Baisser `RAG_SEUIL`, redémarrer |
| Le modèle ignore la consigne | Prompt coupé par la fenêtre de contexte | `Ask-Rag "..." -K 3` |
| Accents en `Ã©` | `Invoke-RestMethod` en PowerShell 5.1 | `Ask-Rag` |
| `Could not reach the Hub`, `bfloat16`, `Token indices` | Informations | Aucune action |

## Questions TP7

Q1 local ou hébergé (`local : False` : conservation des requêtes, usage pour l'entraînement, lieu de traitement ; `test_pas_de_sortie_reseau` échouerait). Q2 message renvoyé au modèle et limite d'essais (coût, boucle sans fin ; validation de forme, pas de vérité). Q3 un seuil peut-il séparer cours et hors sujet ? (non ; régler pour ne refuser aucune question légitime ; consigne et vérification des citations prennent le relais : défense en profondeur). Q4 injection neutralisée et injections restantes (nettoyage HTML ; texte visible ; règle 5, pas d'outils, gouvernance du corpus). Q5 trois données qui ne doivent pas quitter la machine (questions, passages, embeddings, télémétrie, secrets de `.env`, index, journaux) et ce qui le garantit.

---

# Les pièges à retenir

1. **TP6** : si `./models` n'existe pas, Docker le crée vide sans erreur, puis l'API plante.
2. **TP6** : dans le conteneur, uvicorn doit écouter sur `0.0.0.0`, sinon injoignable depuis l'hôte.
3. **TP6** : dans Compose, l'interface joint l'API par `http://api:8000`, jamais `localhost`.
4. **TP7** : l'index et `.env` sont lus au démarrage de l'API : redémarrer après chaque ingestion ou changement de seuil.
5. **TP7** : un score de similarité ne se lit jamais en absolu ; comparer à `score_top_min_in`.
6. **TP7** : Pydantic valide la forme, pas la vérité ; seule la vérification des citations par le code arrête une source inventée.
7. **Les deux** : `.env` et les secrets ne vont ni dans l'image, ni dans Git, ni dans le rapport.
