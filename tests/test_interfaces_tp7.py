"""TP7 : la gestion du corpus et le client HTTP des interfaces. Ni API, ni modèle."""
import pytest

from ui import corpus, rag_api


def test_ajout_remplacement_retrait(tmp_path):
    corpus.ajouter("TP8_enonce.md", "# TP8\n\ntexte".encode(), dossier=tmp_path)
    with pytest.raises(corpus.RefusDocument, match="existe déjà"):
        corpus.ajouter("TP8_enonce.md", b"# autre", dossier=tmp_path)
    corpus.ajouter("TP8_enonce.md", b"# autre", remplacer=True, dossier=tmp_path)
    assert corpus.lister(tmp_path) == [("TP8_enonce.md", 7)]
    corpus.retirer("TP8_enonce.md", dossier=tmp_path)
    assert corpus.lister(tmp_path) == []


@pytest.mark.parametrize("nom, contenu, motif", [
    ("notes.txt", b"x", "Markdown"), ("vide.md", b"  \n", "vide"),
    ("latin.md", "été".encode("latin-1"), "UTF-8"), ("a;b.md", b"x", "nom"),
])
def test_documents_refuses(tmp_path, nom, contenu, motif):
    with pytest.raises(corpus.RefusDocument, match=motif):
        corpus.ajouter(nom, contenu, dossier=tmp_path)


def test_aucun_chemin_hors_du_corpus(tmp_path):
    (tmp_path / "corpus").mkdir()
    cible = corpus.ajouter("../../evasion.md", b"# x", dossier=tmp_path / "corpus")
    assert cible.parent == tmp_path / "corpus" and not (tmp_path / "evasion.md").exists()


def test_question_trop_courte_refusee_avant_l_api():
    r = rag_api.demander("ok", base="http://127.0.0.1:9")
    assert not r.ok and "trop courte" in r.message


def test_api_injoignable_message_lisible():
    r = rag_api.stats(base="http://127.0.0.1:9")
    assert not r.ok and "uvicorn api.main:app" in r.message
