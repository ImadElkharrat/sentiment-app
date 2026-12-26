"""TP7 : les routes /v1/rag, avec un faux pipeline. Ni index, ni modèle : ces tests tournent aussi en CI."""
import importlib
import sys
import types

import pytest
from fastapi.testclient import TestClient

from rag.schemas import AskResponse, StatsResponse


class FauxPipeline:
    def ask(self, question, k, tp):
        if question == "panne":
            raise ConnectionError("http://secret-interne:11434 refuse la connexion")
        return AskResponse(reponse=f"{question} {k} {tp}", citations=[], citations_rejetees=[], confiance=0,
                           hors_corpus=True, llm_appele=False, essais=0, latence_s=0, passages=[])

    def stats(self):
        return StatsResponse(chunks=3, sources={"a.md": 3}, modele_llm="m", modele_embedding="e",
                             local=True, seuil=0.5)

    def reindexer(self, vider):
        if vider is None:
            raise RuntimeError("chemin interne C:\\secret")
        return {"total": 3, "vide": vider, "documents": []}

    def verifier_seuil(self):
        return {"score_top_min_in": 0.7, "seuil": 0.65, "ok": True}


@pytest.fixture
def faux_generate(monkeypatch):
    """Remplace rag.generate, qui importerait ChromaDB et PyTorch."""
    module = types.ModuleType("rag.generate")
    module.RagPipeline = FauxPipeline
    monkeypatch.setitem(sys.modules, "rag.generate", module)


@pytest.fixture
def client(faux_generate):
    from api.rag_main import app

    with TestClient(app) as c:
        yield c


def test_ask_et_stats(client):
    r = client.post("/v1/rag/ask", json={"question": "Docker ?", "k": 3, "tp": "TP6"})
    assert r.status_code == 200 and r.json()["reponse"] == "Docker ? 3 TP6"
    assert client.get("/v1/rag/stats").json()["local"] is True


@pytest.mark.parametrize("corps", [{"question": "ok"}, {}, {"question": "x" * 501}, {"question": "abc", "k": 99}])
def test_question_refusee_422(client, corps):
    assert client.post("/v1/rag/ask", json=corps).status_code == 422


def test_modele_injoignable_503_sans_detail_interne(client):
    r = client.post("/v1/rag/ask", json={"question": "panne"})
    assert r.status_code == 503 and "secret-interne" not in r.text


def test_reindexer_et_seuil(client):
    assert client.post("/v1/rag/ingest").json() == {"total": 3, "vide": False, "documents": []}
    assert client.post("/v1/rag/ingest?vider=true").json()["vide"] is True
    assert client.post("/v1/rag/seuil").json()["ok"] is True


def test_reindexation_en_panne_500_sans_detail(client, monkeypatch):
    from api.rag_main import app

    monkeypatch.setattr(app.state.rag, "reindexer", lambda vider: FauxPipeline().reindexer(None))
    r = client.post("/v1/rag/ingest")
    assert r.status_code == 500 and "secret" not in r.text


def test_rag_non_charge_503():
    from api.rag_main import app

    app.state.rag = None
    assert TestClient(app).get("/v1/rag/stats").status_code == 503


def test_api_principale_rag_en_option(faux_generate, monkeypatch):
    import api.main

    class FauxClassifier:
        model_name = "faux"

    assert not any(getattr(r, "path", "").startswith("/v1/rag") for r in api.main.app.routes)
    monkeypatch.setenv("RAG_ACTIF", "1")
    try:
        avec_rag = importlib.reload(api.main)
        monkeypatch.setattr(avec_rag, "load_model", FauxClassifier)
        with TestClient(avec_rag.app) as c:
            assert c.get("/v1/rag/stats").json()["chunks"] == 3
            assert c.get("/health").status_code == 200
    finally:
        monkeypatch.undo()
        importlib.reload(api.main)
