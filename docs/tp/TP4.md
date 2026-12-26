# TP4 : tests approfondis et qualité

**Énoncé** : [TP4-ENONCE.md](../../TP4-ENONCE.md) · **Compte rendu détaillé** : [semaine4.md](../semaine4.md)

## Objectif

Chercher les défauts de l'API, les corriger, puis installer des garde-fous qui empêchent leur retour.

## Ce qui a été fait

| Étape | Ajout |
| --- | --- |
| Contrat d'entrée | `tests/test_limites.py` : cas aux frontières, et textes tirés au hasard par *hypothesis* |
| Abstention | sous 0,60 de confiance, l'API répond `INDETERMINE` |
| Jeu d'or | `data/jeu_or.csv` : 20 avis écrits à la main, dont 8 difficiles |
| Intégration | `tests/test_integration.py` : démarrage réel, modèle absent, modèle en panne |
| Qualité | ruff, mypy, crochet pre-commit, seuil de couverture de 95 % dans la CI |

## Commandes

```powershell
pip install -r requirements-dev.txt
python -m pytest -q --cov=api --cov-report=term-missing --cov-fail-under=95
python src/courbe_seuil.py
python src/bilan_jeu_or.py
ruff check .
mypy api
pre-commit install
```

## Les défauts trouvés

| Défaut | Trouvé par | Correction |
| --- | --- | --- |
| Trois espaces et texte vide : deux formes de 422 différentes | tests aux limites et hypothesis | règle ajoutée dans le schéma |
| Des mots inventés recevaient NEGATIVE à 0,5162 | essai manuel, puis courbe du seuil | abstention `INDETERMINE` |
| Une panne interne répondait 422 et montrait son message | test d'intégration | toute panne répond 500, sans détail |
| Une étiquette inconnue du modèle serait passée telle quelle | mypy, après ajout de types précis | correspondance explicite, vérifiée au démarrage |
| « Ce n'est pas un mauvais produit » classé négatif | jeu d'or | gardé et déclaré comme erreur connue |

## Résultats

| Seuil d'abstention | Avis traités | Exactitude | Erreurs | Vers un humain |
| --- | --- | --- | --- | --- |
| 0,50 | 58 | 0,879 | 7 | 0 |
| **0,60 (retenu)** | 42 | 0,952 | 2 | 16 |
| 0,70 | 37 | 1,000 | 0 | 21 |

- Couverture de `api/` : de 91 % à **97,8 %**, sans rien exclure.
- Jeu d'or : 14 justes, 5 abstentions, 1 erreur déclarée.
- Suite complète : `85 passed, 1 xfailed` ; ruff et mypy muets.

## À retenir

- **Savoir dire « je ne sais pas »** évite 5 erreurs sur 7, au prix de 28 % des avis relus par un humain.
- ruff n'a trouvé aucun des cinq défauts, mypy un seul, et après avoir précisé les types. Ces outils ne
  remplacent pas les tests.
- Une erreur que l'on ne sait pas corriger reste dans le jeu d'or, déclarée : la retirer la cacherait.
