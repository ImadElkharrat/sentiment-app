# Rapport du TP 8 : le pipeline Kubeflow

**Binôme** : Wiam MATAT (B), Imad EL KHARRAT (A), G1 · Mesures du 26 décembre 2026, Windows 11, Docker 29.10.1,
image `tp8-kfp` (Python 3.12, KFP 2.18.3, pandas 3.1.2, scikit-learn 1.10.0)

Le pipeline automatise l'entraînement du TP5 : préparer les données, entraîner trois modèles
(`ngram_max` = 1, 2, 3), garder le meilleur, le promouvoir s'il atteint le seuil.

## T0 : l'image

`docker build -t tp8-kfp .` : 190 s, image de 775 Mo. `kfp.__version__` : **2.18.3**.

## T1 : sortie du pipeline au seuil 0,80

```
train : 217 avis, test : 73 avis
ngram_max = 1 : F1 macro = 0.8445
ngram_max = 2 : F1 macro = 0.8368
ngram_max = 3 : F1 macro = 0.7693
Meilleur F1 : 0.8445
Modèle promu (F1 = 0.8445)
Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 21.2 s (seuil 0.8, cache inactif)
```

Le modèle promu est le fichier `local_outputs/sentiment-app-2026-12-26-09-41-18-357760/promouvoir/champion`.

## T2 : le graphe

`python pipeline.py` écrit `pipeline.yaml` sans rien exécuter : 4 lignes `image:` et 1 ligne `condition:`
au départ. `raw: '[1, 2, 3]'` est la liste parcourue par `ParallelFor`, et chaque `dependentTasks` est une
flèche du graphe.

```mermaid
flowchart LR
    P[preparer] -->|train, test| E1["entrainer<br/>ngram_max = 1"]
    P --> E2["entrainer<br/>ngram_max = 2"]
    P --> E3["entrainer<br/>ngram_max = 3"]
    P --> E4["entrainer<br/>ngram_max = 4 (T4)"]
    E1 -->|F1, modèle| C[choisir]
    E2 --> C
    E3 --> C
    E4 --> C
    C -->|F1 >= seuil| PR[promouvoir]
    C -->|sinon, T5| R[signaler_refus]
```

> À recopier à la main pour le rendu, comme le demande l'énoncé.

## T3 : sortie au seuil 0,85

```
Meilleur F1 : 0.8445
Task 'choisir' finished with status SUCCESS
Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 16.6 s (seuil 0.85, cache inactif)
```

Mêmes F1, mais aucune ligne « Modèle promu », et le pipeline finit quand même en **SUCCESS**. Ce silence est
gênant : `SUCCESS` veut seulement dire que les étapes prévues se sont déroulées. Une équipe qui surveille
l'état du pipeline croirait qu'un nouveau modèle est en service, alors que l'ancien reste en place.

## T4 : durées et cache

| Lancement | Durée | Étapes exécutées |
| --- | --- | --- |
| Premier, `--cache` | 16,7 s | toutes : `preparer`, 3 × `entrainer`, `choisir`, `promouvoir` |
| Deuxième, rien n'a changé | **0,1 s** | aucune : tout vient du cache, les F1 ne s'affichent pas |
| Troisième, `ngram_max = 4` ajouté | 5,8 s | le nouvel `entrainer` (F1 = **0,7564**), puis `choisir` et `promouvoir` |

Au troisième lancement, `preparer` et les trois premiers essais sont repris du cache : leurs entrées n'ont pas
changé. `choisir` est refait parce que sa liste d'entrées compte un score de plus.

## T5 : l'étape de refus

```python
@dsl.component(base_image=IMAGE)
def signaler_refus(f1: float, seuil: float):
    """Rend le refus visible : sans cette étape, le pipeline finit en SUCCESS sans rien dire."""
    print(f"Refus : F1 = {f1:.4f}, sous le seuil {seuil:.2f}. Aucun modèle promu, le champion reste en place.")
```

Dans `pipeline_sentiment`, au même niveau que le `with dsl.If(...)` :

```python
    with dsl.Else():
        signaler_refus(f1=choix.outputs["Output"], seuil=seuil)
```

| Seuil | Sortie | Durée |
| --- | --- | --- |
| 0,85 | `Refus : F1 = 0.8445, sous le seuil 0.85. Aucun modèle promu, le champion reste en place.` | 21,9 s |
| 0,80 | `Modèle promu (F1 = 0.8445)` | 20,6 s |

Quatre essais à chaque fois. Le refus et la promotion ne s'affichent jamais ensemble : une branche est
toujours `Skipping conditional task ... (condition evaluated to False)`. Après recompilation : **5 lignes
`image:` et 2 lignes `condition:`**, l'une `>= seuil`, l'autre sa négation.

## Réponses aux questions

> L'énoncé `TP8_enonce.md` n'était pas disponible sur le poste. Les questions ci-dessous sont déduites de la
> démarche ; à remplacer par les questions exactes de l'énoncé.

**Q1. Pourquoi chaque composant importe-t-il ses bibliothèques à l'intérieur de la fonction ?** Chaque
composant s'exécute isolé, dans son propre processus, et sur un cluster dans son propre pod. KFP n'envoie que
le code de la fonction : un import placé en haut du fichier n'existe pas là où elle tourne, et provoque une
`NameError`. Les composants ne partagent donc rien d'autre que leurs entrées et sorties déclarées.

**Q2. Que gagne-t-on par rapport au TP5 fait à la main ?** Les étapes, leur ordre et leurs dépendances sont
écrits une fois. Les trois essais sont décrits par une seule boucle (`ParallelFor`), le choix et la promotion
ne dépendent plus d'une personne, et la même description tourne sur le poste puis sur un cluster. En local,
les essais se sont toutefois enchaînés l'un après l'autre (environ 3,5 s chacun, d'après les heures du
journal) : le parallélisme n'apparaît que sur un cluster, où chaque essai est un pod.

**Q3. Comment le cache décide-t-il de refaire une étape ?** Il compare le composant et ses entrées à une
exécution déjà faite. Rien n'a changé : 0,1 s au lieu de 16,7 s. Un quatrième essai ajouté : seul cet essai et
les étapes qui en dépendent sont refaits, en 5,8 s. Revers de la médaille : une étape qui lirait des données
changées sous le même chemin serait reprise du cache à tort.

**Q4. Pourquoi `pipeline.yaml` échouerait-il tel quel sur un cluster ?** Pour deux raisons : le chemin
`/app/data/demo_reviews.csv` n'existe que dans le conteneur local, invisible des pods ; et l'image
`python:3.12-slim` ne contient ni pandas ni scikit-learn. Il faut une image qui contient les bibliothèques et,
pour un petit fichier, les données (partie F, T7). Avec de gros volumes, on lirait plutôt les données depuis un
stockage partagé (S3, MinIO, un volume persistant) ou par un artefact versionné, par exemple avec DVC.

**Q5. Que faut-il pour qu'un refus ne passe pas inaperçu ?** Une étape explicite, comme `signaler_refus`,
qui laisse une trace lisible. En production, il faudrait aller plus loin : une alerte (courriel, message),
une métrique suivie par le tableau de bord, ou faire échouer volontairement l'exécution si l'on veut qu'un
refus apparaisse en rouge.

## Partie F (facultative) : non réalisée

La suite sur Kubeflow demande 16 Go de RAM ; le poste en a 7,7. Kubernetes n'a donc pas été activé.

## Répartition du travail

| Membre | Travail |
| --- | --- |
| Wiam MATAT (B) | T0 à T5, rapport |
| Imad EL KHARRAT (A) | *à compléter* |
