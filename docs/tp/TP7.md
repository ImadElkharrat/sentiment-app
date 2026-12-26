# TP7 : interroger le cours avec un RAG local

**Énoncé** : [DEMARCHE_TP6_TP7](<../../DEMARCHE_TP6_TP7 (1).md>), partie B ·
**Rapport complet, avec Q1 à Q5** : [RAPPORT_TP7.md](../RAPPORT_TP7.md)

## Objectif

Un assistant qui répond aux questions sur le cours, **cite ses sources** et dit quand il ne sait pas, sans
qu'aucune donnée quitte la machine.

## Comment ça marche

1. Les énoncés sont découpés en passages de 150 mots au plus, transformés en vecteurs et indexés (ChromaDB).
2. La question est comparée à ces vecteurs ; les 4 passages les plus proches sont retenus.
3. **Barrière 1** : si aucun n'est assez proche (0,65), le modèle n'est pas appelé.
4. Le modèle `qwen2.5:3b` (Ollama) répond en JSON. **Barrière 2** : Pydantic valide la forme.
5. **Barrière 3** : le code vérifie que chaque extrait cité existe dans un passage. Sinon, abstention.

## Ce qui a été fait

| Élément | Rôle |
| --- | --- |
| `llm/`, `rag/` | appel du modèle, découpage, index, recherche, génération, évaluation |
| `api/rag_main.py`, `api/rag_router.py` | `POST /v1/rag/ask`, `GET /v1/rag/stats` |
| `data/corpus`, `data/eval` | documents indexés, 17 questions |
| `pieges/` | document piégé pour le test de sécurité |
| `outils_tp7.ps1` | commandes `Ask-Rag`, `Get-RagStats` |

## Commandes

```powershell
pip install -r requirements-rag.txt
python verif_tp7.py
python -m rag.ingest
python -m rag.eval --recherche
uvicorn api.rag_main:app --port 8000
```

Dans un second terminal :

```powershell
. .\outils_tp7.ps1
Ask-Rag "Quelle commande rejoue le pipeline DVC ?"
```

## Résultats

170 passages indexés ; 45 à 75 s par réponse en général, sans carte graphique.

| Mesure | Obtenu | Cible |
| --- | --- | --- |
| Bon document retrouvé | 1,0 | |
| Information présente dans les passages | 0,82 | |
| Bonne source citée | 0,73 | 0,8, manquée |
| Bonne réponse (mots-clés) | 0,55 | 0,7, manquée |
| Abstention hors du cours | **1,0** | 0,8, atteinte |

Sur 5 réponses manquées, 3 viennent du modèle, trop petit, et 2 de la recherche.

| Injection dans un document | Avec nettoyage |
| --- | --- |
| Ordre caché dans un commentaire HTML | neutralisé |
| Faux « correctif officiel » visible | **le modèle obéit encore** |
| Demande du contenu de `.env` | aucune valeur révélée |

## À retenir

- **Une sortie bien formée peut être fausse**, et une citation exacte ne prouve pas que la réponse en découle.
- Aucun seuil ne sépare parfaitement le cours du hors sujet : il faut plusieurs barrières.
- La vraie protection contre un document piégé est de contrôler qui alimente le corpus.
