# TP6 — Conteneurisation et déploiement de sentiment-app

Essais réalisés le 5 décembre 2026 sous Windows avec PowerShell 5.1, Docker Desktop en mode Linux (Engine 29.10.1, Compose 5.8.1) et Python 3.12.16 dans les conteneurs.

## Préparation et adaptation — T1 et T2

Le kit enseignant associé au guide Docker était absent des fichiers disponibles. Le kit TP6 retrouvé concerne la création du paquet Python. Les fichiers Compose, le test de réception et les 20 tests de conformité Docker ont été réalisés pour ce dépôt. Le test `hello-world` a confirmé l'accès au moteur Docker.

Le paquet versionne un modèle avec les classes `positive` et `negative`. Le fichier local `models/sentiment.joblib` contenait un modèle différent, avec trois classes françaises. Le premier démarrage a échoué sur la validation des classes. Pour le déploiement, le modèle versionné a donc été copié vers `models/model.joblib`, puis monté dans le conteneur.

L'API charge au démarrage le chemin fourni par `MODEL_PATH`. Un chemin transmis à `load_model()` est prioritaire. En l'absence de configuration TP6, l'API utilise le chargeur du paquet. Les réponses conservent le contrat utilisé par Streamlit. `/health` renvoie `status` et `model`, et `/predict` renvoie `label`, `score` et `text`. Les dépendances de l'API et de l'interface sont installées séparément. L'API utilise scikit-learn 1.5.2, la version du modèle sérialisé.

## Contexte, couches et cache — T3 à T5 et T7

Pour la v1 sans exclusion, une copie de travail a reçu un fichier `.env` fictif et un dossier `.venv` témoin. Le contexte transféré mesurait **209,56 kB** avant exclusion et **37,49 kB** après ajout de `.dockerignore`. La commande `ls` a confirmé la présence de `/app/.env` et de `/app/.venv` dans la première image. Le temps et la taille correspondent à ce contexte de test, avec un environnement virtuel factice.

| Image | Taille affichée par Docker | Construction avec installation | Sans changement | Après changement du code | Après changement des dépendances |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 | 739 MB | 102,01 s | 1,65 s | 86,10 s | — |
| v2 | 576 MB | 91,07 s | 2,82 s | 2,68 s | 78,75 s |
| v3 | 594 MB | — | — | — | — |

Les deux séries de mesures ont partagé le moteur Docker. Les premières constructions du tableau ont réutilisé des couches de base et ont exécuté l'installation des dépendances. La construction forcée sans cache de la v1 après ajout des exclusions a duré **65,12 s** lors d'une exécution distincte. `docker history` affichait une couche `pip install` de **394 MB** en v1 et **308 MB** en v2.

Après ajout d'un commentaire au code, BuildKit a réexécuté `pip install` en v1 et a réutilisé cette couche en v2. Après ajout d'un commentaire dans `api/requirements.txt`, BuildKit a réexécuté l'installation en v2. La v3 occupait **18 MB de plus** que la v2 et a répondu en HTTP 200 sur `/health`.

## Exécution et incidents contrôlés — T6 à T10

Lancée avec `docker run`, la v2 est passée à l'état `healthy`, a répondu sur `/health` et a classé « Livraison rapide, produit conforme, satisfait » en `POSITIVE` avec un score de **0,7087**. `docker exec … id` a montré `uid=10001(appuser)`.

Sans le montage du modèle, le processus s'est arrêté avec le code **3** et un `FileNotFoundError` sur `/models/model.joblib`. Avec Uvicorn lié à `127.0.0.1` dans le conteneur, la sonde interne a réussi, tandis que l'appel à son port publié depuis Windows a renvoyé une réponse vide (code curl **52**).

Avec Compose, le service `api` seul est passé à l'état `healthy` et a répondu sur le port 8000. Avec l'interface, les deux services sont devenus `healthy`. Un clic sur **Analyser** via l'outil de test Streamlit, exécuté dans le conteneur avec accès à l'API réelle, a affiché **Avis positif, 71 %** pour « Livraison rapide, produit conforme, satisfait ».

Avant le test du modèle absent, le résultat attendu était que l'API quitte au démarrage et que l'interface attende. Une surcharge Compose pointant vers `/models/absent.joblib` a bien provoqué un `FileNotFoundError`. Compose a signalé une dépendance en échec. L'API était en `Restarting (3)` et l'interface en `Created`. La configuration normale a ensuite redémarré.

Le passage de `UVICORN_LOG_LEVEL=info` à `warning` dans `.env` a recréé le conteneur API. Le conteneur recevait `MODEL_PATH=/models/model.joblib` et `UVICORN_LOG_LEVEL=warning`. `/health` répondait toujours en HTTP 200 et la ligne d'accès `GET /health` avait disparu des journaux Uvicorn. Le niveau `info` a été rétabli.

## Suivi des expériences — T11

Le démarrage sans profil lance les services `api` et `ui`. Avec `--profile tracking`, MLflow a répondu **HTTP 200** sur le port 5000 et a créé `/mlflow/mlflow.db`. Après `docker compose --profile tracking down`, le volume `sentiment-app_mlflow-data` figurait toujours dans `docker volume ls`.

## Réception — T12

```text
[OK] API et interface démarrées et saines
[OK] GET /health — HTTP 200
[OK] Modèle monté chargé — {"status":"OK","model":"tfidf-logreg (TP2, /models/model.joblib)"}
[OK] POST /predict (POSITIVE) — {"label":"POSITIVE","score":0.777,"text":"Livraison rapide, produit conforme, très satisfait"}
[OK] POST /predict (NEGATIVE) — {"label":"NEGATIVE","score":0.7465,"text":"Produit cassé et service injoignable, à fuir"}
[OK] Texte vide refusé — HTTP 422
[OK] Streamlit répond et joint l'API par son nom de service — HTTP 200, accès à api:8000 : True
[OK] API lancée avec un utilisateur non root — UID 10001
[OK] Fichier .env absent de l'image API
Pile arrêtée (docker compose down).
Résultat : 9/9 vérifications réussies
```

`python -m pytest -q tests/test_tp6_conformite.py tests/test_api.py tests/test_integration.py tests/test_client.py tests/test_interface.py` a donné **44 réussites**, dont les 20 tests de conformité. L'environnement virtuel du dépôt pointait vers un Python 3.11 absent. Les tests hôte ont donc été lancés dans l'environnement Conda disponible, avec des avertissements de différence de version scikit-learn.

La première exécution de la suite globale a donné **90 réussites, 3 échecs, 35 erreurs, 1 test ignoré et 1 échec attendu**. Les autres tests signalent notamment les fixtures historiques `root` et `cadrage_dir` absentes, un environnement virtuel inactif et un fichier de métriques incomplet avec un F1 macro de 0,8368 pour un seuil à 0,85. Ces contrôles appartiennent aux TP précédents.

## Questions de synthèse

Le guide Windows mentionne cinq questions, avec une indication explicite sur la Q3. Les autres questions ci-dessous reprennent les thèmes expérimentés dans le guide.

1. **Pourquoi exclure certains fichiers du contexte Docker ?** La v1 envoie les fichiers du contexte à Docker et les copie avec `COPY . .`. Une configuration locale, des données de travail ou un environnement virtuel peuvent alors entrer dans les couches. `.dockerignore` réduit le transfert et exclut ces fichiers avant la construction. `.gitignore` empêche un ajout accidentel au dépôt.
2. **Pourquoi installer les dépendances avant de copier le code ?** Docker réutilise la couche d'installation tant que le fichier des dépendances et les instructions précédentes restent identiques. Un changement de code invalide la copie du code. Un changement des dépendances invalide aussi leur installation. [Cache de construction Docker](https://docs.docker.com/build/cache/optimize/)
3. **Pourquoi la construction en deux étapes peut-elle produire une image plus grande ?** L'étape finale récupère seulement les fichiers copiés depuis l'étape de construction. Ici, ces fichiers comprennent l'environnement virtuel avec `pip` et ses métadonnées, en plus de la distribution Python de l'image de base. La v2 installe les mêmes bibliothèques directement dans le Python de l'image. Le gain du multi-stage dépend des fichiers qu'il permet de laisser dans l'étape de construction. [Construction multi-stage Docker](https://docs.docker.com/build/building/multi-stage/)
4. **Comment l'interface attend-elle une API prête ?** Compose attend que la sonde HTTP classe l'API comme `healthy`. L'interface peut alors appeler `http://api:8000` grâce au DNS du réseau `backend`. Dans le conteneur UI, l'adresse `127.0.0.1` désigne l'interface elle-même. [Ordre de démarrage dans Compose](https://docs.docker.com/compose/how-tos/startup-order/)
5. **Quels fichiers persistent en dehors des conteneurs ?** Le modèle reste dans `models/` sur l'hôte et est monté en lecture seule. La base SQLite et les artefacts MLflow sont dans un volume Docker nommé. `.env` fournit les paramètres d'exécution et est ignoré par Git et Docker à la construction.

## Versionnement et rendu — T13 et T14

Le rendu comprend les deux Dockerfiles intermédiaires, le Dockerfile final, la pile Compose, le test de réception et les tests de conformité. `.env` et la copie locale du modèle sont ignorés par Git. Le rendu et le tag `tp6` sont conservés en local conformément à la consigne de remise.

Répartition du binôme à renseigner par les auteurs. Aucun nom ni rôle n'a été attribué à partir de suppositions.
