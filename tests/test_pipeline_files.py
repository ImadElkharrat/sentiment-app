"""TP5 : cohérence de dvc.yaml, params.yaml, MLproject et python_env.yaml."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
RACINE = Path(__file__).resolve().parents[1]


def lire(nom):
    return yaml.safe_load((RACINE / nom).read_text(encoding="utf-8"))


def test_params_du_pipeline_existent_dans_params_yaml():
    params = lire("params.yaml")
    for etape in lire("dvc.yaml")["stages"].values():
        for cle in etape.get("params", []):
            section, nom = cle.split(".")
            assert nom in params[section], f"{cle} déclaré dans dvc.yaml mais absent de params.yaml"


def test_train_depend_des_sorties_de_prepare():
    etapes = lire("dvc.yaml")["stages"]
    assert set(etapes["prepare"]["outs"]) <= set(etapes["train"]["deps"])


def test_metrique_hors_cache_dvc():
    metriques = lire("dvc.yaml")["stages"]["train"]["metrics"]
    assert {"models/metrics.json": {"cache": False}} in metriques


def test_mlproject_declare_train_et_son_environnement():
    projet = lire("MLproject")
    assert (RACINE / projet["python_env"]).exists()
    train = projet["entry_points"]["train"]
    assert "ngram_max" in train["parameters"]
    assert "{ngram_max}" in train["command"]


def test_seuil_de_promotion_raisonnable():
    assert 0.5 < lire("params.yaml")["promote"]["min_f1"] < 1
