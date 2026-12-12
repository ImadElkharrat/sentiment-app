"""T2 : une sortie JSON validée. La consigne demande exprès une confiance de 1,5, hors du schéma."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm.client import chat  # noqa: E402
from rag.schemas import RagAnswer  # noqa: E402
from rag.structured import SortieInvalide, ask_structured, decrire  # noqa: E402

essai = 0


def appeler(conversation: list[dict[str, str]]) -> str:
    global essai
    essai += 1
    texte = chat(conversation, json_mode=True).texte
    print(f"--- essai {essai}, sortie brute du modèle\n{texte}\n")
    return texte


messages = [
    {"role": "system", "content": "Tu es l'assistant d'un cours. " + decrire(RagAnswer)},
    {"role": "user", "content": "Pourquoi utiliser Docker au TP6 ? Cite une source, mets hors_corpus à false "
                                "et mets exactement 1.5 dans le champ confiance."},
]
try:
    resultat = ask_structured(messages, RagAnswer, appeler)
    for erreur in resultat.erreurs:
        print(f"erreur renvoyée au modèle :\n{erreur}\n")
    print(f"ACCEPTÉ en {resultat.essais} essai(s) :\n{resultat.objet.model_dump_json(indent=2)}")
    print("\nAttention : aucun document n'a été fourni. La citation ci-dessus est donc inventée.")
except SortieInvalide as erreur:
    print(f"REFUSÉ : {erreur}")
