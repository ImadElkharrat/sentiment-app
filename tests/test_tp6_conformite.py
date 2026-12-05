"""TP6 : conformité des fichiers de conteneurisation (aucun Docker nécessaire, ils tournent en CI)."""
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
DOCKERFILE = (RACINE / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = [ligne.strip() for ligne in (RACINE / ".dockerignore").read_text(encoding="utf-8").splitlines()
                if ligne.strip() and not ligne.startswith("#")]
GITIGNORE = (RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()


def instructions(texte: str) -> list[str]:
    """Les instructions d'un Dockerfile, une par ligne logique (suites « \\ » recollées)."""
    texte = re.sub(r"\\\n\s*", " ", texte)
    return [ligne.strip() for ligne in texte.splitlines() if ligne.strip() and not ligne.lstrip().startswith("#")]


INSTR = instructions(DOCKERFILE)


def premier_index(prefixe: str) -> int:
    return next(i for i, ligne in enumerate(INSTR) if ligne.startswith(prefixe))


# --- Dockerfile ----------------------------------------------------------------

def test_image_de_base_epinglee_et_slim():
    bases = [ligne.split()[1] for ligne in INSTR if ligne.startswith("FROM")]
    assert bases and all(base.startswith("python:3.12-slim") for base in bases), bases


def test_deux_etapes_builder_et_runtime():
    froms = [ligne for ligne in INSTR if ligne.startswith("FROM")]
    assert len(froms) == 2
    assert froms[0].endswith("AS builder") and froms[1].endswith("AS runtime")
    assert any(ligne.startswith("COPY --from=builder") for ligne in INSTR)


@pytest.mark.parametrize("variable", ["PIP_NO_CACHE_DIR=1", "PYTHONUNBUFFERED=1",
                                      "PYTHONDONTWRITEBYTECODE=1", "MODEL_PATH=/models/sentiment.joblib"])
def test_variables_d_environnement(variable):
    assert any(ligne.startswith("ENV") and variable in ligne for ligne in INSTR), variable


def test_dependances_avant_le_code_pour_le_cache():
    assert premier_index("COPY requirements-api.txt") < premier_index("RUN pip install") \
        < premier_index("COPY api")


def test_utilisateur_non_root():
    assert any(re.match(r"RUN useradd .*--uid 10001 appuser", ligne) for ligne in INSTR)
    assert INSTR[premier_index("USER")] == "USER appuser"
    assert premier_index("USER") > premier_index("COPY api")


def test_healthcheck_avec_python_sur_health():
    ligne = INSTR[premier_index("HEALTHCHECK")]
    for reglage in ("--interval=10s", "--timeout=3s", "--start-period=10s", "--retries=5"):
        assert reglage in ligne
    assert "python" in ligne and "/health" in ligne and "curl" not in ligne


def test_cmd_forme_exec_sur_0_0_0_0():
    cmd = INSTR[premier_index("CMD")]
    assert cmd.startswith('CMD ["uvicorn"'), "forme exec attendue"
    assert '"0.0.0.0"' in cmd and '"8000"' in cmd


def test_le_modele_n_est_pas_copie_dans_l_image():
    assert not any(ligne.startswith("COPY") and "models" in ligne for ligne in INSTR)


# --- .dockerignore et .gitignore ---------------------------------------------------

@pytest.mark.parametrize("motif", [".git", ".venv", "__pycache__", ".env", "models/", "data/", "tests/"])
def test_dockerignore_exclut(motif):
    assert motif in DOCKERIGNORE


def test_env_jamais_versionne():
    assert ".env" in [ligne.strip() for ligne in GITIGNORE]
    assert (RACINE / ".env.example").exists()


# --- docker-compose.yml ----------------------------------------------------------

yaml = pytest.importorskip("yaml")


@pytest.fixture(scope="module")
def compose():
    return yaml.safe_load((RACINE / "docker-compose.yml").read_text(encoding="utf-8"))


def test_compose_nom_reseau_et_volume(compose):
    assert compose["name"] == "sentiment-app"
    assert "backend" in compose["networks"] and "mlflow-data" in compose["volumes"]


def test_compose_api(compose):
    api = compose["services"]["api"]
    assert api["env_file"] == ".env"
    assert api["environment"]["MODEL_PATH"] == "/models/sentiment.joblib"
    assert "${API_PORT:-8000}:8000" in api["ports"]
    assert "./models:/models:ro" in api["volumes"]
    assert api["restart"] == "unless-stopped" and "healthcheck" in api


def test_compose_ui_joint_l_api_par_son_nom(compose):
    ui = compose["services"]["ui"]
    assert ui["build"]["dockerfile"] == "ui/Dockerfile"
    assert ui["environment"]["API_URL"] == "http://api:8000"
    assert ui["depends_on"]["api"]["condition"] == "service_healthy"
    assert "${UI_PORT:-8501}:8501" in ui["ports"]


def test_compose_mlflow_facultatif(compose):
    mlflow = compose["services"]["mlflow"]
    assert mlflow["profiles"] == ["tracking"]
    assert mlflow["image"] == "ghcr.io/mlflow/mlflow:v3.4.0"
    assert any(v.startswith("mlflow-data:") for v in mlflow["volumes"])


def test_ui_dockerfile_sans_modele_ni_localhost():
    texte = (RACINE / "ui" / "Dockerfile").read_text(encoding="utf-8")
    assert "API_URL=http://api:8000" in texte and "localhost" not in texte
    assert "USER appuser" in texte and "joblib" not in texte


# --- le modèle se place par MODEL_PATH ----------------------------------------------

def test_model_path_prioritaire(monkeypatch, tmp_path):
    from sentiment_app import predict

    monkeypatch.setenv("SENTIMENT_MODELE", str(tmp_path / "b.joblib"))
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "a.joblib"))
    assert predict.chemin_modele() == tmp_path / "a.joblib"
    monkeypatch.delenv("MODEL_PATH")
    assert predict.chemin_modele() == tmp_path / "b.joblib"
