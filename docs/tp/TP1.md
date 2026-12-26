# TP1 : cadrer une application IA et préparer l'environnement

**Binôme** : Imad EL KHARRAT (A), Wiam MATAT (B), G1 · **Énoncé** : [TP1-ENONCE.md](../../TP1-ENONCE.md)

## Objectif

Choisir la bonne approche **avant** de coder (règles, machine learning, RAG ou modèle génératif), puis mettre
en place un dépôt que les deux membres peuvent installer et tester à l'identique.

## Ce qui a été fait

### Les trois fiches de cadrage

| Cas | Approche | Critères qui justifient le choix | Seuil visé |
| --- | --- | --- | --- |
| [Ordonnances en pharmacie](../cadrage/cas1-pharmacie.md) | **Règles métier** | (b) les champs obligatoires sont fixés par la réglementation, chaque blocage s'explique ; (c) coût quasi nul ; (d) une erreur engage la santé du patient | rappel de 100 % sur les ordonnances incomplètes, moins de 5 % de fausses alertes |
| [Règlement intérieur](../cadrage/cas2-reglement.md) | **RAG** | (a) pas de questions-réponses étiquetées ; (b) il faut citer l'article ; (d) une réponse inventée trompe l'étudiant sur ses droits | 90 % de réponses bien sourcées sur 50 questions |
| [Avis négatifs](../cadrage/cas3-avis-negatifs.md) | **Machine learning** | (a) historique d'avis étiquetés ; (c) milliers d'avis par jour, coût et latence très faibles | F1 macro d'au moins 0,85, rappel supérieur à 0,90 sur les négatifs |

Le troisième cas devient le fil rouge des TP suivants. Le deuxième annonce le TP7.

### L'environnement et le dépôt

- Python 3.11 dans un environnement virtuel `.venv`, dépendances épinglées dans `requirements.txt`.
- Dépôt GitHub partagé, un commit par membre, `.gitignore` qui exclut `.venv`, `.env` et les modèles.

## Commandes

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/check_setup.py
python -m pytest tests/test_cadrage.py tests/test_git_history.py -q
git shortlog -sn --all
```

## Résultats

| Contrôle | Résultat |
| --- | --- |
| `python --version` | 3.11.9 |
| `check_setup.py` | `0 erreur(s), 0 avertissement(s)` |
| Tests des fiches et de l'historique Git | `15 passed` |
| Auteurs | deux : ImadElkharrat et WIAM MATAT |

## À retenir

- **L'IA n'est pas toujours la réponse.** Quand la règle est écrite et stable, un programme classique est plus
  sûr, moins cher et entièrement explicable.
- Les quatre critères de choix : (a) données étiquetées, (b) vérifiabilité, (c) coût par requête,
  (d) conséquence d'une erreur.
- Python 3.11 est imposé parce que les versions épinglées de pandas et scikit-learn n'ont pas de version
  précompilée pour les Python plus récents.
