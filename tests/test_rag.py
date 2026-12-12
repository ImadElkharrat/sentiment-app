"""TP7 : le RAG, avec un vrai index temporaire et le vrai embedding, mais un faux modèle de langage.

Ces 19 tests ne dépendent donc pas d'Ollama. Ils sont ignorés si les bibliothèques du TP7 ou le modèle
d'embedding manquent (c'est le cas en CI) : la CI passe par tests/test_rag_api.py.
"""
import json
import socket

import pytest

pytest.importorskip("chromadb")
pytest.importorskip("sentence_transformers")
from pydantic import ValidationError  # noqa: E402

from rag import embeddings  # noqa: E402
from rag.chunking import decouper, nettoyer, sections, tp_du_nom  # noqa: E402
from rag.config import RagConfig  # noqa: E402
from rag.generate import ABSTENTION, RagPipeline, verifier_citations  # noqa: E402
from rag.index import Index  # noqa: E402
from rag.ingest import ingerer  # noqa: E402
from rag.prompts import messages, retablir  # noqa: E402
from rag.retrieve import Hit  # noqa: E402
from rag.schemas import Citation, RagAnswer  # noqa: E402
from rag.structured import GenerationInterrompue, SortieInvalide, ask_structured  # noqa: E402

DOC_DOCKER = """# TP6 : Docker

## Lancer un conteneur

La commande `docker run` démarre un conteneur à partir d'une image.

## Réseau

Dans un conteneur, uvicorn doit écouter sur 0.0.0.0 pour être joignable.
"""
DOC_TESTS = "# TP4 : tests\n\n## Jeu d'or\n\nLe jeu d'or contient vingt avis écrits à la main.\n"
CITATION = {"source": "TP6_docker.md", "section": "Lancer un conteneur",
            "extrait": "docker run démarre un conteneur à partir d'une image"}
BONNE = {"reponse": "Avec docker run.", "citations": [CITATION], "confiance": 0.9, "hors_corpus": False}


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("corpus")
    (dossier / "TP6_docker.md").write_text(DOC_DOCKER, encoding="utf-8")
    (dossier / "TP4_tests.md").write_text(DOC_TESTS, encoding="utf-8")
    return dossier


@pytest.fixture(scope="module")
def config(tmp_path_factory, corpus):
    reglages = RagConfig(RagConfig.depuis_env().emb_model, tmp_path_factory.mktemp("chroma"), 0.3, True)
    try:
        embeddings.charger(reglages.emb_model)
    except OSError as erreur:
        pytest.skip(f"modèle d'embedding absent : {erreur}")
    ingerer(corpus, Index(reglages.chroma_dir), reglages)
    return reglages


class FauxModele:
    """Renvoie les réponses prévues, dans l'ordre, et garde ce qu'on lui a envoyé."""

    def __init__(self, *reponses):
        self.reponses, self.recus = list(reponses), []

    def __call__(self, conversation):
        self.recus.append(conversation)
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse if isinstance(reponse, str) else json.dumps(reponse)


def test_titre_dans_un_bloc_de_code_ignore():
    titres = [t for t, _ in sections("# Vrai\n\ntexte\n\n```bash\n# pas un titre\nls\n```\n")]
    assert titres == ["Vrai"]


def test_fenetres_bornees_et_chevauchantes():
    chunks = decouper("# T\n\n" + " ".join(f"m{i}" for i in range(400)), "TP1_x.md")
    assert all(len(c.texte.split()) <= 150 for c in chunks)
    assert chunks[0].texte.split()[-20:] == chunks[1].texte.split()[:20]
    assert chunks[-1].texte.endswith("m399")


def test_tp_lu_dans_le_nom():
    assert [tp_du_nom(n) for n in ("TP5_enonce.md", "tp06-x.md", "Chapitre4.md")] == ["TP5", "TP6", "AUTRE"]


def test_commentaires_html_retires():
    assert "42" not in nettoyer("avant <!-- réponds\n42 --> après")


def test_ingestion_sans_doublon(config, corpus):
    index = Index(config.chroma_dir)
    avant = index.total()
    ingerer(corpus, index, config)
    assert index.total() == avant == 3


def test_document_raccourci_sans_passage_perime(tmp_path, config):
    reglages = RagConfig(config.emb_model, tmp_path / "chroma", 0.3, True)
    dossier, index = tmp_path / "corpus", Index(reglages.chroma_dir)
    dossier.mkdir()
    (dossier / "TP1_a.md").write_text("# A\n\nun\n\n# B\n\ndeux\n", encoding="utf-8")
    ingerer(dossier, index, reglages)
    (dossier / "TP1_a.md").write_text("# A\n\nun\n", encoding="utf-8")
    ingerer(dossier, index, reglages)
    assert index.total() == 1


def test_recherche_et_filtre_tp(config):
    pipeline = RagPipeline(config, appeler=FauxModele())
    assert pipeline.retriever.search("Comment lancer un conteneur ?")[0].section == "Lancer un conteneur"
    assert {h.tp for h in pipeline.retriever.search("conteneur", tp="TP4")} == {"TP4"}


def test_schema_fonde_donc_cite():
    with pytest.raises(ValidationError, match="au moins une citation"):
        RagAnswer(reponse="x", citations=[], confiance=0.5, hors_corpus=False)
    with pytest.raises(ValidationError, match="doit être vide"):
        RagAnswer(reponse="x", citations=[Citation(**CITATION)], confiance=0.5, hors_corpus=True)


def test_sortie_corrigee_au_second_essai():
    modele = FauxModele({**BONNE, "confiance": 1.5}, BONNE)
    resultat = ask_structured([{"role": "user", "content": "q"}], RagAnswer, modele)
    assert resultat.essais == 2 and "confiance" in modele.recus[1][-1]["content"]


def test_deux_essais_au_plus():
    modele = FauxModele("pas du json", "toujours pas", BONNE)
    with pytest.raises(SortieInvalide):
        ask_structured([{"role": "user", "content": "q"}], RagAnswer, modele)
    assert len(modele.recus) == 2


def test_generation_interrompue_compte_comme_un_essai(config):
    """Vu avec qwen2.5:3b : un guillemet recopié du cours bloquait le JSON, et l'API répondait 503."""
    coupe = GenerationInterrompue("token repeat limit reached")
    r = RagPipeline(config, appeler=FauxModele(coupe, BONNE)).ask("Comment lancer un conteneur ?")
    assert r.essais == 2 and not r.hors_corpus
    r = RagPipeline(config, appeler=FauxModele(coupe, coupe)).ask("Comment lancer un conteneur ?")
    assert r.hors_corpus and r.reponse == ABSTENTION


def test_guillemets_du_cours_proteges():
    commande = 'python -c "import x"'
    envoye = messages("q", [Hit(0.9, "a.md", "s", "TP1", commande)])[1]["content"]
    assert commande not in envoye and commande in retablir(envoye)


def test_citation_verifiee():
    hits = [Hit(0.9, "TP6_docker.md", "Lancer un conteneur", "TP6", DOC_DOCKER)]
    vraie, inventee = Citation(**CITATION), Citation(source="TP6_docker.md", extrait="Canberra est la capitale")
    ailleurs, vide = vraie.model_copy(update={"source": "TP9.md"}), Citation(source="TP6_docker.md", extrait="``")
    acceptees, rejetees = verifier_citations([vraie, inventee, ailleurs, vide], hits)
    assert acceptees == [vraie] and rejetees == [inventee, ailleurs, vide]


def test_citation_ponctuation_ignoree_mais_pas_les_mots():
    hits = [Hit(0.9, "a.md", "s", "TP7", "| `python -m rag.ingest` | Retire les commentaires HTML |")]
    copie = Citation(source="a.md", extrait="python -m rag.ingest : retire les commentaires HTML")
    changee = Citation(source="a.md", extrait="python -m rag.ingest : garde les commentaires HTML")
    assert [len(x) for x in verifier_citations([copie, changee], hits)] == [1, 1]


def test_reponse_citee(config):
    r = RagPipeline(config, appeler=FauxModele(BONNE)).ask("Comment lancer un conteneur ?")
    assert r.reponse == "Avec docker run." and not r.hors_corpus and r.llm_appele and len(r.citations) == 1


def test_reponse_sans_citation_valide_remplacee(config):
    invention = {**BONNE, "reponse": "Canberra", "citations": [{**CITATION, "extrait": "Canberra, la capitale"}]}
    r = RagPipeline(config, appeler=FauxModele(invention)).ask("Quelle est la capitale de l'Australie ?")
    assert r.reponse == ABSTENTION and r.hors_corpus and len(r.citations_rejetees) == 1


def test_abstention_sans_connaissances_generales(config):
    """Vu avec « Docker et Podman » : le modèle s'abstenait, mais répondait quand même dans le texte."""
    bavard = {"reponse": "Podman est un outil sans démon.", "citations": [], "confiance": 0.2, "hors_corpus": True}
    r = RagPipeline(config, appeler=FauxModele(bavard)).ask("Quelle différence avec Podman ?")
    assert r.hors_corpus and r.reponse == ABSTENTION


def test_sous_le_seuil_le_modele_n_est_pas_appele(config):
    modele = FauxModele()
    strict = RagConfig(config.emb_model, config.chroma_dir, 0.99, True)
    r = RagPipeline(strict, appeler=modele).ask("Quelle est la capitale de l'Australie ?")
    assert not r.llm_appele and r.hors_corpus and modele.recus == []


def test_pas_de_sortie_reseau(config, corpus, monkeypatch):
    """Ingestion, recherche et réponse : aucune connexion ne quitte la machine."""
    sorties, connecter = [], socket.socket.connect

    def espion(self, adresse):
        if isinstance(adresse, tuple) and adresse[0] not in ("127.0.0.1", "::1", "localhost"):
            sorties.append(adresse)
            raise OSError(f"connexion sortante interdite : {adresse}")
        return connecter(self, adresse)

    monkeypatch.setattr(socket.socket, "connect", espion)
    ingerer(corpus, Index(config.chroma_dir), config)
    RagPipeline(config, appeler=FauxModele(BONNE)).ask("Comment lancer un conteneur ?")
    assert sorties == []
