"""Le découpage du cours en passages (TP7, T4) : d'abord aux titres, puis par fenêtres de mots."""
import re
from dataclasses import dataclass

MOTS_MAX = 150
CHEVAUCHEMENT = 20

TITRE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
CLOTURE = re.compile(r"^\s*(```|~~~)")
COMMENTAIRE = re.compile(r"<!--.*?-->", re.DOTALL)
NUMERO_TP = re.compile(r"TP[-_ ]?(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    tp: str
    section: str
    texte: str


def nettoyer(markdown: str) -> str:
    """Retire les commentaires HTML : invisibles à la lecture, mais lus par le modèle (T8)."""
    return COMMENTAIRE.sub("", markdown)


def tp_du_nom(nom: str) -> str:
    trouve = NUMERO_TP.search(nom)
    return f"TP{int(trouve.group(1))}" if trouve else "AUTRE"


def sections(markdown: str) -> list[tuple[str, str]]:
    """(titre, texte) par section. Un « # » dans un bloc de code n'est pas un titre."""
    resultat: list[tuple[str, str]] = []
    titre, dans_code = "Introduction", False
    lignes: list[str] = []
    for ligne in markdown.splitlines():
        if CLOTURE.match(ligne):
            dans_code = not dans_code
        trouve = None if dans_code else TITRE.match(ligne)
        if trouve:
            resultat.append((titre, "\n".join(lignes).strip()))
            titre, lignes = trouve.group(2).strip(), []
        else:
            lignes.append(ligne)
    resultat.append((titre, "\n".join(lignes).strip()))
    return [(t, texte) for t, texte in resultat if texte]


def fenetres(texte: str, mots_max: int, chevauchement: int) -> list[str]:
    """Morceaux d'au plus mots_max mots ; la mise en page d'origine est conservée."""
    mots = list(re.finditer(r"\S+", texte))
    if len(mots) <= mots_max:
        return [texte] if mots else []
    pas, morceaux = mots_max - chevauchement, []
    for debut in range(0, len(mots), pas):
        bloc = mots[debut:debut + mots_max]
        morceaux.append(texte[bloc[0].start():bloc[-1].end()])
        if debut + mots_max >= len(mots):
            break
    return morceaux


def decouper(markdown: str, source: str, mots_max: int | None = None,
             chevauchement: int = CHEVAUCHEMENT) -> list[Chunk]:
    """Les passages d'un document. L'identifiant est stable : réingérer ne crée pas de doublon."""
    taille = mots_max or MOTS_MAX
    tp = tp_du_nom(source)
    chunks: list[Chunk] = []
    for titre, texte in sections(markdown):
        for morceau in fenetres(texte, taille, chevauchement):
            chunks.append(Chunk(f"{source}::{len(chunks):04d}", source, tp, titre, morceau))
    return chunks
