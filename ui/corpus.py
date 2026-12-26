"""Gestion des fichiers de data/corpus (TP7, partie C), séparée de l'interface pour être testée.

Règles : Markdown seulement, encodé en UTF-8, un nom de fichier simple. Le numéro de TP dans le nom
(TP8_enonce.md) devient la métadonnée « tp » ; sans lui, elle vaut AUTRE.
"""
import re
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[1] / "data" / "corpus"
NOM_VALIDE = re.compile(r"^[\w.() -]+\.md$")


class RefusDocument(ValueError):
    """Le document ne peut pas entrer dans le corpus ; le message s'affiche tel quel."""


def lister(dossier: Path = CORPUS) -> list[tuple[str, int]]:
    return [(f.name, f.stat().st_size) for f in sorted(dossier.glob("*.md"))]


def verifier(nom: str, contenu: bytes) -> str:
    """Renvoie le texte du document, ou lève RefusDocument avec la raison."""
    nom = Path(nom).name  # jamais de chemin : rien ne s'écrit hors de data/corpus
    if not nom.lower().endswith(".md"):
        raise RefusDocument(f"{nom} : seuls les fichiers Markdown (.md) sont acceptés.")
    if not NOM_VALIDE.match(nom):
        raise RefusDocument(f"{nom} : nom de fichier non accepté (lettres, chiffres, - _ . et espaces).")
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise RefusDocument(f"{nom} : le fichier n'est pas encodé en UTF-8.") from None
    if not texte.strip():
        raise RefusDocument(f"{nom} : le fichier est vide.")
    return texte


def ajouter(nom: str, contenu: bytes, remplacer: bool = False, dossier: Path = CORPUS) -> Path:
    texte = verifier(nom, contenu)
    cible = dossier / Path(nom).name
    if cible.exists() and not remplacer:
        raise RefusDocument(f"{cible.name} existe déjà : cochez « Remplacer » pour le mettre à jour.")
    cible.write_text(texte, encoding="utf-8")
    return cible


def retirer(nom: str, dossier: Path = CORPUS) -> None:
    cible = dossier / Path(nom).name
    if not cible.exists():
        raise RefusDocument(f"{cible.name} n'est pas dans le corpus.")
    cible.unlink()
