# TP5 : l'interface Streamlit, puis MLflow et DVC

Deux sujets portent le numéro 5 : l'interface (partie A) et le suivi des expériences (partie B).

---

# Partie A : l'interface Streamlit

**Énoncé** : [TP5-ENONCE.md](../../TP5-ENONCE.md) · **Notes** : [semaine5.md](../semaine5.md)

## Objectif

Donner au service client une page pour analyser un avis, ou tout un fichier d'avis.

## Ce qui a été fait

`ui/app.py` affiche, `ui/client.py` parle à l'API et traduit ses réponses, l'API décide. La page ne charge
jamais le modèle : le réentraîner ne demande aucun changement dans l'interface.

```powershell
uvicorn api.main:app --reload      # terminal 1
streamlit run ui/app.py            # terminal 2, puis http://localhost:8501
```

## Résultats (modèle du TP2)

| Essai | Affichage |
| --- | --- |
| Avis positif / négatif | Avis positif, 78 % / Avis négatif, 75 % |
| « xqzvb wlkptr grombu » | Je ne sais pas : à faire vérifier par un humain, 52 % |
| Trois espaces | Texte refusé |
| API arrêtée | API injoignable : lancez d'abord uvicorn api.main:app |
| `data/avis_exemple.csv` (6 avis) | 3 positifs, 2 négatifs, 1 à vérifier |

Tests : `97 passed, 1 xfailed`, dont 12 nouveaux.

---

# Partie B : MLflow et DVC

**Énoncé** : [TP5_complet.md](../../TP5_complet.md)

## Objectif

Pouvoir répondre à « quel modèle, avec quels réglages, sur quelles données ? ». Git suit le code, **DVC** les
données et le pipeline, **MLflow** les essais et le modèle servi.

## Ce qui a été fait

| Fichier | Rôle |
| --- | --- |
| `params.yaml` | les réglages : `ngram_max`, `min_df`, seuil de promotion |
| `dvc.yaml`, `dvc.lock` | le pipeline `prepare` puis `train`, et ses empreintes |
| `src/prepare.py` | nettoie, retire les doublons, découpe |
| `src/promote.py` | enregistre le meilleur essai sous l'alias `champion`, s'il dépasse 0,80 |
| `MLproject` | lancement standard par `mlflow run` |

## Commandes

```powershell
$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"
dvc repro
dvc exp run --set-param train.ngram_max=3
python src/promote.py
python src/predict.py --registre "Le film est excellent, je recommande."
mlflow ui --backend-store-uri $env:MLFLOW_TRACKING_URI
```

## Résultats

`prepare` retire 98 doublons sur 290 avis : il reste 144 avis d'entraînement et 48 de test.

| `ngram_max` | F1 macro | Vocabulaire |
| --- | --- | --- |
| 1 | 0,7496 | 112 termes |
| 2 (référence) | 0,7913 | 274 termes |
| **3** | **0,8333** | 463 termes |

- **Promotion** : l'essai `ngram_max = 3` devient la version 1, alias `champion`. Avec un seuil de 0,85, il est
  refusé, code de retour 1.
- **`min_df` à 3** : seule l'étape `train` est relancée, `prepare` n'utilise pas ce réglage.

Ces chiffres diffèrent de l'énoncé, qui part d'un autre jeu de données (217 avis d'entraînement, 73 de test).

## À retenir

- Le F1 baisse de 0,879 (TP2) à 0,7913 parce que les doublons ont été retirés : certains avis étaient à la fois
  dans l'entraînement et dans le test. Le score du TP2 était donc optimiste.
- Le code client charge `models:/sentiment@champion`. Pour changer de modèle, on déplace l'alias, pas le code.
- Le code de retour 1 sert aux programmes : une CI s'arrête, aucun mauvais modèle n'est servi.

## Difficultés

| Problème | Solution |
| --- | --- |
| `dvc init` échoue (`_DIR_MARK`) | `pathspec==0.12.*`, et mypy 1.19 pour rester compatible |
| `dvc push` n'envoie rien sous Windows | règle `data/*.*` au lieu de `data/*` dans `.gitignore` |
| MLflow 2.17 incompatible avec SQLAlchemy 2.1 | `sqlalchemy==2.0.*` |
| Deux anciens tests échouent avec ce modèle | ils attendent celui du TP2 : `python src/train.py` le remet |
