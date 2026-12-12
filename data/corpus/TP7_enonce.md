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

