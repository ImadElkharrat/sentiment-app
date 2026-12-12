# TP6 : conteneuriser l'API et la déployer avec Docker Compose

**Wiam MATAT, G1** · Mesures du 5 décembre 2026, complétées le 12 décembre (Docker 29.10.1) · Docker 29.8.2, Compose v5.5.1, Docker Desktop
(moteur WSL 2, 12 processeurs, 3,9 Go de mémoire), PowerShell sous Windows 11.

> Le kit du TP (`appliquer_tp6.py`, `tests/test_tp6_conformite.py`, `scripts/smoke_test.py`, modèle de
> ce rapport) n'était pas disponible sur le poste : ces fichiers ont été écrits d'après
> `AIDE-MEMOIRE_TP6` et `TP6_marche_a_suivre_WINDOWS.md`, adaptés au dépôt (le modèle s'appelle
> `models/sentiment.joblib`, l'API passe par le paquet `sentiment_app` du TP6 packaging, et
> `tests/test_api.py` compte 6 tests).

## 1. Ce qui a été construit

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | image de l'API (v3) : deux étapes `builder` / `runtime`, utilisateur `appuser` (uid 10001), `HEALTHCHECK` en Python, `CMD` en forme exec sur `0.0.0.0` |
| `etapes/Dockerfile.v1`, `etapes/Dockerfile.v2` | les versions intermédiaires, gardées pour la comparaison |
| `ui/Dockerfile` | image de l'interface Streamlit (`API_URL=http://api:8000`) |
| `docker-compose.yml` | services `api` et `ui`, `mlflow` derrière le profil `tracking`, réseau `backend`, volume `mlflow-data` |
| `.dockerignore`, `.env.example` | ce qui n'entre pas dans l'image ; les réglages (le vrai `.env` n'est jamais versionné) |
| `requirements-api.txt`, `requirements-ui.txt` | les seules dépendances de chaque image (`requirements.txt` contient tout le semestre, torch compris) |
| `scripts/smoke_test.py`, `tests/test_tp6_conformite.py` | test de réception (9 vérifications), tests de conformité des fichiers (25) |

T2 : le chemin du modèle vient de l'environnement, `MODEL_PATH` (prioritaire), puis `SENTIMENT_MODELE`,
sinon `models/sentiment.joblib`. L'API journalise `Modèle chargé depuis /models/sentiment.joblib`.
Le modèle n'entre jamais dans l'image : il est monté en lecture seule (`./models:/models:ro`).

## 2. Mesures

### T3 : le contexte de construction

| | Contexte envoyé à Docker | Image obtenue |
| --- | --- | --- |
| sans `.dockerignore` | **2,74 Go**, 8 min 23 s de transfert | **4,43 Go** |
| avec `.dockerignore` | **3,13 ko** | 738 Mo |

Sans `.dockerignore`, `ls -a /app` montre `.env` (clés `API_KEY`, `API_URL`...), `.git`, `.venv`,
`models/sentiment.joblib`, `mlflow.db`, et même la photo du compte rendu du TP5 : tout le dossier est
copié par `COPY . .`, secrets compris. L'essentiel du volume vient de `.venv` (2,6 Go : tout le
semestre, PyTorch compris) et de `.git` (136 Mo) ; le reste du dépôt pèse environ 50 Mo.

### T4, T5, T7 : taille des images et cache

| Image | Taille disque | Contenu compressé |
| --- | --- | --- |
| `sentiment-api:v1` (naïve : `COPY . .` puis `pip install`) | 738 Mo | 210 Mo |
| `sentiment-api:v2` (couches ordonnées, `PIP_NO_CACHE_DIR`, non root) | **576 Mo** | 134 Mo |
| `sentiment-api:v3` (deux étapes, version finale) | 593 Mo | 138 Mo |

| Construction | Durée |
| --- | --- |
| v1 à froid | 86 s, dont 41,5 s de `pip install` (couche de 393 Mo) |
| v1 sans aucun changement | 3,5 s |
| v1 après une ligne ajoutée à `api/main.py` | **92,8 s** |
| v2 à froid | 75,9 s |
| v2 après une ligne ajoutée à `api/main.py` | **8,5 s** (`pip install` : `CACHED`) |
| v2 corrigée (utilisateur créé avant la copie du code), 3 essais le 12/12 | 7,0 s, 3,6 s, 3,1 s |
| v3 après une ligne ajoutée à `api/main.py`, 3 essais le 12/12 | **4,0 s, 4,7 s, 2,7 s** |
| v2 après une ligne ajoutée à `requirements-api.txt` | **86,2 s** (installation refaite) |
| v3 à froid | 73 s |

### T6 : le conteneur à la main

- `docker run -d --name api-tp6 -p 8000:8000 -v .../models:/models:ro sentiment-api:v2` : `healthy`
  en 7 s ; `/health` → `{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}` ;
  `/predict` « Excellent produit je recommande vivement » → `POSITIVE`, 0,6863 ;
  `docker exec api-tp6 id` → `uid=10001(appuser) gid=10001(appuser)`.
- **Panne 1, sans volume** : `FileNotFoundError: modèle introuvable : /models/sentiment.joblib absent`,
  puis `Application startup failed. Exiting.`
- **Panne 2, `--host 127.0.0.1`** : le conteneur est `Up (healthy)` (le contrôle de santé, lancé de
  l'intérieur, réussit), mais `curl.exe http://localhost:8001/health` échoue (code 52, réponse vide).
  `127.0.0.1` désigne le conteneur lui-même : le port publié ne mène à rien.

### T8 à T11 : Compose

- `docker compose up -d --build --wait` : `api` puis `ui`, toutes deux `(healthy)` ; l'interface
  classe un avis par `http://api:8000` (POSITIVE 0,7035 ; « xqzvb wlkptr grombu » → INDETERMINE ;
  trois espaces → « Texte refusé »).
- **Expérience du T9** (`MODEL_PATH: /models/absent.joblib`) : prédiction faite avant l'essai :
  l'interface ne démarre pas, puisqu'elle attend une API `healthy`. Observé :
  `dependency failed to start: container sentiment-app-api-1 is unhealthy`, `api Restarting (3)`,
  `ui Created`. L'API plante en boucle (`restart: unless-stopped`), l'interface n'est jamais lancée.
- **T10** (`UVICORN_LOG_LEVEL=warning` dans `.env`) : `Container sentiment-app-api-1 Recreate` ;
  plus aucune ligne `GET /health ... 200 OK` dans les journaux (0 en une minute, contre 2 en 20 s
  à `info`) ; `env` dans le conteneur montre `UVICORN_LOG_LEVEL=warning` et
  `MODEL_PATH=/models/sentiment.joblib`.
- **T11** : sans `--profile tracking`, `mlflow` n'apparaît pas ; avec, il répond `200` sur le port
  5000 ; après `down`, le volume `sentiment-app_mlflow-data` est toujours listé.

### T12 : réception

```
[OK ] 1. api et ui démarrent et deviennent healthy (--wait)
[OK ] 2. contrôle de santé de l'api : healthy
[OK ] 3. GET /health répond 200 et OK
[OK ] 4. POST /predict classe un avis positif
[OK ] 5. POST /predict classe un avis négatif
[OK ] 6. POST /predict refuse un texte d'espaces (422)
[OK ] 7. l'interface Streamlit répond
[OK ] 8. l'api ne tourne pas en root (uid 10001)
[OK ] 9. l'image ne contient ni .env ni modèle (volume /models)

9/9 vérifications réussies
```

`pytest -q tests/test_tp6_conformite.py` : 25 passed. `pytest -q` : 149 passed, 1 xfailed avec le
modèle du TP2. `ruff check .` et `mypy api` : muets.

### Objectifs mesurables

| Objectif | Résultat |
| --- | --- |
| O1 `/health` répond 200 | oui |
| O2 reconstruction en moins de 5 s après une modification du code, dépendances `CACHED` | oui avec la version finale (v3) : 2,7 à 4,7 s |
| O3 non root, `.env` et `.venv` absents de l'image, `healthy` | oui : uid 10001, vérifications 2, 8 et 9 |
| O4 configuration sans reconstruire | oui : `UVICORN_LOG_LEVEL` changé dans `.env`, conteneur recréé, image inchangée (T10) |
| O5 `compose up --wait`, `ui` démarrée après `api` | oui (T9) |
| O6 test de réception 9/9, `pytest` | 9/9 ; 25 tests de conformité verts (la suite complète du dépôt est plus grande que celle du kit) |

## 3. Réponses aux questions

**Q1. Le cache : v1 contre v2, puis `requirements` modifié en v2.** Docker réutilise une couche tant
que ses entrées, et celles de toutes les couches précédentes, n'ont pas changé. Dans la v1, `COPY . .`
précède `pip install` : un commentaire dans `api/main.py` change la copie, donc les dépendances sont
réinstallées (92,8 s). Dans la v2, la liste des dépendances est copiée et installée avant le code : le
même commentaire ne refait que la copie du code (3 à 7 s), et `pip install` reste `CACHED`. Si l'on
modifie `requirements-api.txt`, la v2 réinstalle tout (86,2 s) : c'est voulu, puisque les dépendances
ont pu changer. Nous avons aussi vu qu'une seule ligne mal placée coûte du temps : `useradd` après la
copie du code était refait à chaque fois.

**Q2. Le réseau : `0.0.0.0` et `http://api:8000`.** Chaque conteneur a sa propre interface locale.
Si uvicorn écoute sur `127.0.0.1`, il n'accepte que les appels venus du conteneur lui-même : dans notre
essai, le conteneur était `healthy`, mais `curl` depuis Windows échouait (code 52). Avec `0.0.0.0`, il
écoute sur toutes les interfaces, dont celle que Docker relie au port publié. Pour la même raison,
l'interface ne peut pas appeler `localhost`, qui la désignerait elle-même : sur le réseau `backend`,
Compose associe le nom de chaque service à son conteneur, d'où `http://api:8000`. Ce port est celui du
conteneur : changer `API_PORT` ne modifie que l'accès depuis Windows.

**Q3. Le multi-étapes : v3 contre v2.** La v3 pèse 593 Mo, la v2 576 Mo : 17 Mo de plus, pas de moins.
D'après `docker history`, l'essentiel de l'image est la couche des paquets Python (322 Mo :
scikit-learn, SciPy, NumPy...), dont l'API a besoin pour fonctionner ; notre code ne pèse qu'environ
100 ko. Les deux étapes ne peuvent donc rien retirer d'important, et l'environnement virtuel ajoute sa
propre copie de pip. Le vrai gain est venu de `PIP_NO_CACHE_DIR` (738 à 576 Mo). Le multi-étapes réduit
vraiment la taille quand la construction demande des outils inutiles ensuite : compilateur `gcc`,
en-têtes, Node.js pour construire une page web, etc.

**Q4. Le modèle en volume plutôt que dans l'image.**

| Avantages | Inconvénients |
| --- | --- |
| On change de modèle sans reconstruire l'image : on remplace le fichier et on redémarre l'API | L'image seule ne suffit pas : sans le fichier, l'API refuse de démarrer (panne 1 du T6) |
| L'image reste indépendante du modèle, qui a son propre cycle de vie (DVC, MLflow) et ne part pas avec elle | Rien ne garantit que l'image et le modèle vont ensemble : un autre poste peut monter un autre fichier, ou un modèle entraîné avec une autre version de scikit-learn |

Il vaut mieux embarquer le modèle quand on veut un livrable unique et figé (une étiquette d'image égale
une version exacte du modèle, retour arrière simple) ou quand la machine cible n'a pas de stockage
partagé. Ici, le modèle ne pèse que 10 ko : la taille n'est pas l'argument, c'est la possibilité de le
réentraîner sans toucher à l'image.

**Q5. Hygiène et secrets.** Sans `.dockerignore`, deux risques, constatés au T3. D'abord la fuite de
secrets : `.env` (avec `API_KEY`) et l'historique Git étaient dans l'image, lisibles par quiconque la
récupère ; supprimer le fichier dans une couche suivante n'y changerait rien, car il reste dans la
couche précédente. Ensuite le contexte énorme : 2,74 Go envoyés et une image de 4,43 Go, avec un
`.venv` Windows inutilisable sous Linux. Pour fournir une clé sans la mettre ni dans l'image ni dans
Git, on la donne à l'exécution : `.env`, ignoré par Git et par Docker, lu par `env_file` ; en
production, les secrets de Compose ou de l'orchestrateur. Jamais `ENV` ni `ARG`. Contrôle fait :
`docker history --no-trunc` et `docker image inspect` sur `sentiment-api:tp6` ne contiennent aucune
trace d'`API_KEY`.

## 4. Difficultés rencontrées

| Symptôme | Cause | Correction |
| --- | --- | --- |
| `failed to connect to the docker API ... dockerDesktopLinuxEngine` | Docker Desktop arrêté | le lancer |
| `Docker Desktop is unable to start` | données réglées sur `E:\DockerDesktop`, lecteur débranché (`mkdir E:\DockerDesktop: The system cannot find the path specified`) | réglage `CustomWslDistroDir` retiré : données sur C: |
| construction de 25 min, image de 4,43 Go | pas de `.dockerignore` : 2,74 Go de contexte | `.dockerignore` (3,13 ko de contexte) |
| `pip install` refait à chaque modification du code | `COPY . .` avant `pip install` | dépendances copiées et installées d'abord |
| image de 738 Mo | cache de pip conservé | `PIP_NO_CACHE_DIR=1` |
| panne 1 sans message, au premier essai | port 8000 déjà pris par la pile Compose lancée plus tôt | autre port publié (8010), ou `docker compose down` d'abord |
| `requirements.txt` du dépôt trop lourd pour une image | il contient tout le semestre (torch, mlflow, dvc) | `requirements-api.txt` et `requirements-ui.txt` dédiés |

## 5. Répartition du travail du binôme

| Membre | Travail |
| --- | --- |
| Wiam MATAT (B) | préparation du poste, Dockerfile v1 à v3, Compose, mesures T3 à T12, rapport |
| Imad EL KHARRAT (A) | *à compléter* |
