"""Une sortie JSON validée par Pydantic (TP7, T2), avec une seule chance de correction."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)
Messages = list[dict[str, str]]
MAX_ESSAIS = 2


class SortieInvalide(RuntimeError):
    """Le modèle n'a pas produit d'objet conforme dans le nombre d'essais permis."""


class GenerationInterrompue(RuntimeError):
    """Le serveur a coupé la génération (le modèle se répétait) : un essai raté, pas une panne."""


@dataclass
class Resultat(Generic[T]):
    objet: T
    essais: int
    erreurs: list[str]


def decrire(schema: type[BaseModel]) -> str:
    return ("Réponds uniquement par un objet JSON conforme à ce schéma, sans texte autour :\n"
            + json.dumps(schema.model_json_schema(), ensure_ascii=False))


def resumer(erreur: ValidationError) -> str:
    """Les erreurs de Pydantic, en une ligne par champ : c'est ce que le modèle doit corriger."""
    return "\n".join(f"- {'.'.join(str(x) for x in e['loc']) or 'objet'} : {e['msg']}"
                     for e in erreur.errors())


def ask_structured(messages: Messages, schema: type[T], appeler: Callable[[Messages], str],
                   max_essais: int = MAX_ESSAIS) -> Resultat[T]:
    """Demande, valide ; en cas d'échec, renvoie au modèle sa sortie et l'erreur, puis réessaie."""
    conversation = list(messages)
    erreurs: list[str] = []
    for essai in range(1, max_essais + 1):
        texte = ""
        try:
            texte = appeler(conversation)
            return Resultat(schema.model_validate_json(texte), essai, erreurs)
        except GenerationInterrompue:
            erreurs.append("- objet : génération interrompue ; n'écris aucun guillemet double dans les textes")
        except ValidationError as erreur:
            erreurs.append(resumer(erreur))
        conversation += [
            {"role": "assistant", "content": texte or "{}"},
            {"role": "user", "content": "Ta réponse ne respecte pas le schéma :\n" + erreurs[-1]
             + "\nCorrige-la et renvoie uniquement l'objet JSON complet."},
        ]
    raise SortieInvalide(f"échec après {max_essais} essais :\n" + erreurs[-1])
