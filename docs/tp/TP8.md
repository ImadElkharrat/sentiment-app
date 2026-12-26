# TP8 : automatiser l'entraînement avec un pipeline Kubeflow

**Démarche** : `DEMARCHE_TP7_TP8`, partie E · **Rapport complet** : [RAPPORT_TP8.md](../RAPPORT_TP8.md)

## Objectif

Refaire automatiquement ce que le TP5 faisait à la main : préparer, entraîner trois modèles, garder le
meilleur, le promouvoir seulement s'il atteint le seuil.

## Ce qui a été fait

| TP5, à la main | TP8, dans le pipeline (`tp8/pipeline.py`) |
| --- | --- |
| `src/prepare.py` | composant `preparer` |
| `src/train.py`, lancé trois fois | composant `entrainer`, répété par `dsl.ParallelFor` |
| recherche du meilleur essai dans MLflow | composant `choisir` |
| `src/promote.py` et l'alias `champion` | `dsl.If`, puis `promouvoir` ; sinon `signaler_refus` (ajouté au T5) |

Tout tourne dans le conteneur `tp8-kfp` : `.venv` n'est pas nécessaire.

## Commandes (depuis le dossier `tp8`)

```powershell
docker build -t tp8-kfp .
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py            # seuil 0,80
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.85       # refus
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
docker run --rm -v "${PWD}:/app" tp8-kfp python pipeline.py          # compile pipeline.yaml
```

## Résultats

| `ngram_max` | F1 macro |
| --- | --- |
| **1** | **0,8445** (promu) |
| 2 | 0,8368 |
| 3 | 0,7693 |
| 4 (T4) | 0,7564 |

| Mesure | Résultat |
| --- | --- |
| Exécution complète | 16,6 à 21,9 s |
| Relance identique avec cache | 0,1 s |
| Relance avec un essai de plus | 5,8 s |
| Seuil 0,85, avant le T5 | `SUCCESS`, mais rien ne signale le refus |
| Seuil 0,85, après le T5 | `Refus : F1 = 0.8445, sous le seuil 0.85` |

## À retenir

- **`SUCCESS` ne veut pas dire « modèle promu »** : sans étape de refus, un refus passe inaperçu.
- Chaque composant est isolé : ses imports doivent être dans la fonction.
- Le cache ne refait que ce dont les entrées ont changé.
- Sur un cluster, les pods ne voient ni les fichiers du poste ni les bibliothèques absentes de l'image.
- La partie F (Kubeflow sur Kubernetes) n'a pas été faite : elle demande 16 Go de RAM, le poste en a 7,7.
