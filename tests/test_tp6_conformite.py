"""Vérifications du TP6 indépendantes du moteur Docker."""

import re
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def lire(chemin: str) -> str:
    return (ROOT / chemin).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def compose() -> dict:
    return yaml.safe_load(lire("docker-compose.yml"))


def test_gitignore_exclut_env():
    assert ".env" in lire(".gitignore").splitlines()


@pytest.mark.parametrize("motif", [".git", ".venv", ".env", "models/"])
def test_dockerignore_exclut(motif):
    assert motif in lire(".dockerignore").splitlines()


def test_modele_configure_utilise_pour_predire(monkeypatch, tmp_path):
    from api.model import load_model

    class Pipeline:
        classes_ = ["positive", "negative"]

        def predict(self, textes):
            assert textes == ["Un avis"]
            return ["negative"]

        def predict_proba(self, textes):
            assert textes == ["Un avis"]
            return np.array([[0.05, 0.95]])

    chemin = tmp_path / "autre.joblib"

    def charger(path):
        assert path == chemin
        return Pipeline()

    monkeypatch.setenv("MODEL_PATH", str(chemin))
    monkeypatch.setattr("api.model.charger_modele", charger)
    journal = Mock()
    monkeypatch.setattr("api.model.logger.info", journal)
    resultat = load_model().predict("Un avis")
    assert resultat == {"label": "NEGATIVE", "score": 0.95, "text": "Un avis"}
    journal.assert_called_once_with("Modèle chargé depuis %s", chemin)


def test_chemin_explicite_prioritaire(monkeypatch, tmp_path):
    from api.model import load_model

    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "configure.joblib"))
    explicite = tmp_path / "explicite.joblib"
    with pytest.raises(FileNotFoundError, match=re.escape(str(explicite))):
        load_model(explicite)


def test_cache_dependances_avant_code():
    for chemin in ("etapes/Dockerfile.v2", "Dockerfile"):
        dockerfile = lire(chemin)
        assert (dockerfile.index("COPY api/requirements.txt")
                < dockerfile.index("RUN pip install") < dockerfile.index("COPY api ./api"))


def test_pip_sans_cache():
    for chemin in ("etapes/Dockerfile.v2", "Dockerfile", "ui/Dockerfile"):
        assert "PIP_NO_CACHE_DIR=1" in lire(chemin)


def test_utilisateur_non_root():
    for chemin in ("etapes/Dockerfile.v2", "Dockerfile", "ui/Dockerfile"):
        dockerfile = lire(chemin)
        assert "--uid 10001 appuser" in dockerfile and "\nUSER appuser\n" in dockerfile


def test_healthcheck_present():
    for chemin in ("etapes/Dockerfile.v2", "Dockerfile", "ui/Dockerfile"):
        dockerfile = lire(chemin)
        assert "HEALTHCHECK " in dockerfile and "/health" in dockerfile


def test_commande_forme_exec():
    assert '\nCMD ["uvicorn", "api.main:app"' in lire("Dockerfile")
    assert '\nCMD ["streamlit", "run", "ui/app.py"' in lire("ui/Dockerfile")


def test_construction_en_deux_etapes():
    dockerfile = lire("Dockerfile")
    assert len(re.findall(r"^FROM ", dockerfile, re.MULTILINE)) == 2
    assert " AS builder" in dockerfile and "COPY --from=builder /opt/venv /opt/venv" in dockerfile


def test_api_compose(compose):
    api = compose["services"]["api"]
    assert compose["name"] == "sentiment-app"
    assert api["image"] == "sentiment-api:tp6"
    assert "/health" in api["healthcheck"]["test"][-1]


def test_modele_monte_en_lecture_seule(compose):
    api = compose["services"]["api"]
    assert api["environment"]["MODEL_PATH"] == "/models/model.joblib"
    assert "./models:/models:ro" in api["volumes"]


def test_reseau_et_redemarrage(compose):
    assert "backend" in compose["networks"]
    for nom in ("api", "ui"):
        service = compose["services"][nom]
        assert service["networks"] == ["backend"]
        assert service["restart"] == "unless-stopped"


def test_interface_attend_api_saine(compose):
    assert compose["services"]["ui"]["depends_on"]["api"]["condition"] == "service_healthy"


def test_interface_utilise_le_dns_compose(compose):
    ui = compose["services"]["ui"]
    assert ui["environment"]["API_URL"] == "http://api:8000"
    assert ui["build"]["dockerfile"] == "ui/Dockerfile"


def test_ports_et_configuration_locale(compose):
    services = compose["services"]
    assert services["api"]["env_file"] == ".env"
    assert services["api"]["ports"][0].endswith("${API_PORT:-8000}:8000")
    assert services["ui"]["ports"][0].endswith("${UI_PORT:-8501}:8501")
    assert "UVICORN_LOG_LEVEL=info" in lire(".env.example")


def test_mlflow_facultatif_et_persistant(compose):
    mlflow = compose["services"]["mlflow"]
    assert mlflow["profiles"] == ["tracking"]
    assert mlflow["volumes"] == ["mlflow-data:/mlflow"]
    assert "mlflow-data" in compose["volumes"]
    assert "sqlite:////mlflow/mlflow.db" in mlflow["command"]
