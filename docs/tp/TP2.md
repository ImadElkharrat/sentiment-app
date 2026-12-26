# TP2 : entraîner, évaluer et sauvegarder un modèle de sentiment

**Énoncé** : [TP2-ENONCE.md](../../TP2-ENONCE.md) · **Analyse des erreurs** : [semaine2.md](../semaine2.md)

## Objectif

Obtenir un modèle qui classe un avis en positif ou négatif, mesuré honnêtement et réentraînable en une commande.

## Ce qui a été fait

| Fichier | Rôle |
| --- | --- |
| `src/make_demo.py` | génère 290 avis, toujours les mêmes (graine 42) : 80 positifs, 80 négatifs, 100 mitigés, 30 neutres |
| `src/train.py` | découpe 80/20, entraîne, mesure, sauvegarde |
| `src/evaluate.py` | matrice de confusion et exemples d'erreurs |
| `src/predict.py` | la fonction `predict(texte)`, réutilisée par l'API |

**Le modèle** : TF-IDF (mots et paires de mots) suivi d'une régression logistique, réunis dans un seul
`Pipeline`. Le découpage se fait **avant** la vectorisation, sinon le jeu de test influence l'entraînement.

## Commandes

```powershell
python src/make_demo.py
python src/train.py                 # jeu de démonstration
python src/evaluate.py
python src/train.py --allocine      # 20 000 vrais avis de films
python -m pytest -q
```

## Résultats

| Jeu de données | Entraînement / test | F1 macro |
| --- | --- | --- |
| Démonstration | 232 / 58 | **0,879** (316 termes) |
| Allociné | 16 000 / 4 000 | **0,9205** |

Seuil demandé : 0,85. Matrice de confusion sur le jeu de démonstration :

| | prédit négatif | prédit positif |
| --- | --- | --- |
| **vrai négatif** | 27 | 2 |
| **vrai positif** | 5 | 24 |

Tests : `42 passed`.

![Entraînement](../captures/tp2-c3-train.png)

## Analyse des 7 erreurs

Elles portent toutes sur des avis **mitigés**, qui se retournent en cours de phrase : « Taille trop petite…,
sauf que ensuite produit conforme, très satisfait » est prédit négatif. Le sac de mots additionne des mots
sans voir leur ordre. Les paires de mots, déjà utilisées, ne suffisent pas : le retournement porte sur toute
la phrase. Il faudrait une représentation qui tient compte du contexte (embeddings de phrase, CamemBERT).

## À retenir

- **Le modèle n'est jamais dans Git**, seulement sa mesure, `models/metrics.json` : il se refait en une commande.
- Plus de données réelles donnent un meilleur score, même avec un modèle simple.
- Lire les erreurs apprend plus que le score seul.
