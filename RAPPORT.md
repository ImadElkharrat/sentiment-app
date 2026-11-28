# Rapport — TP 5 : MLflow et DVC

## Expériences et promotion

| `ngram_max` | F1 macro | Run MLflow |
|---:|---:|---|
| 1 | 0,8445 | `81d64bd126b04dd3ade9d0b7cfa16b9d` |
| 2 | 0,8368 | `9d04a5ab23fa41249a5001db7d592d9d` |
| 3 | 0,7693 | `2fda682801834894bff5bb283d98cb63` |

Le meilleur run est celui avec `ngram_max=1`. Un vocabulaire enrichi ne garantit pas une meilleure classification : avec seulement 290 avis, les bigrammes et trigrammes sont plus rares et plus spécifiques, donc risquent d'ajouter des caractéristiques peu fiables. Le modèle unigramme s'appuie davantage sur des mots récurrents.

MLflow affiche les paramètres dans **Parameters**, `f1_macro` dans **Metrics** et `metrics.json` dans **Artifacts**. Le modèle journalisé du meilleur run est accessible par `models:/m-8f825c60b9d64c528da1c91c3c626aa6`. Le registre l'a promu comme `sentiment` version 1, puis l'alias `champion` a été déplacé vers la version 2 par l'essai du point d'entrée de promotion.

L'alias `champion` désigne la version actuellement servie ; le client peut donc continuer à charger `models:/sentiment@champion` lors d'une mise à jour, sans changer de numéro dans son code. Un refus de promotion retourne le code 1 afin qu'une étape CI puisse échouer et bloquer le déploiement. Le seuil retenu (`min_f1: 0.80`) accepte le meilleur run (0,8445) et refuse un score insuffisant ; en production, il devrait être défini à partir des exigences métier et mesuré sur une validation indépendante.

## Réponses aux questions

1. Le F1 macro donne le même poids à chaque classe, contrairement à l'accuracy qui peut être dominée par la classe majoritaire. Par exemple, avec 95 avis positifs et 5 négatifs, prédire « positif » partout donne 95 % d'accuracy mais un rappel nul pour les négatifs et un F1 macro faible.
2. `ngram_max=1` obtient le meilleur score (0,8445) : les résultats ne confirment pas qu'un vocabulaire plus riche améliore toujours la classification.
3. Le chemin du modèle du meilleur run est donné ci-dessus ; ses paramètres, métrique et artefact sont visibles dans les onglets MLflow correspondants.
4. `champion` est un alias mobile plutôt qu'une version figée : on peut changer le modèle servi sans modifier le client ni redéployer son code.
5. Le code non nul signale un échec à l'appelant ; une CI peut ainsi interrompre le pipeline avant déploiement.
6. `data/demo_reviews.csv.dvc` contient le chemin, la taille et l'empreinte MD5 (`e571bd82aa2c9513b35175d53d49f547`). Git versionne ce petit descripteur, tandis que le CSV est stocké dans le cache DVC et le remote.
7. Après suppression du CSV, `dvc pull` le récupère du remote et vérifie son empreinte. Je n'ai pas supprimé le dossier de données de travail afin de préserver les fichiers existants ; le remote local a été synchronisé et `dvc status -c` confirme qu'il est à jour.
8. `deps` liste les fichiers d'entrée, `params` les réglages, `outs` les sorties versionnées/cacheables et `metrics` les mesures comparables. Une modification de `src/train.py` invalide et relance `train`, sans relancer `prepare`.
9. Le changement de `min_df` de 2 à 3 relance uniquement `train` et produit un F1 de 0,8312 ; `prepare` reste en cache car ce paramètre ne lui appartient pas.
10. La ligne de la révision Git représente l'état commité ; `workspace` montre les fichiers actuellement appliqués. Lors de l'essai `ngram_max=3`, l'expérience DVC a appliqué ses paramètres au workspace, qui affichait donc 0,7693, même si la révision Git n'avait pas changé.

**Bonus — DVC et MLflow Projects.** `dvc.yaml` décrit le graphe complet, ses dépendances, paramètres, sorties et son cache reproductible. `MLproject` déclare des points d'entrée et leur environnement pour lancer une commande. Il ne remplace pas DVC pour rejouer sélectivement toutes les étapes et suivre leurs entrées/sorties. Les points d'entrée `train` et `promote` ont tous deux été exécutés.

## Tests

Les tests ciblés TP 5 : **32 passed**.

La suite globale `pytest -q` de ce dépôt a donné : **91 passed, 1 skipped, 1 xfailed, 2 failed, 35 errors**. Les erreurs incluent des fixtures manquantes (`cadrage_dir`) et des tests de l'application hors du périmètre TP 5 ; le résultat ciblé TP 5 est vert.
