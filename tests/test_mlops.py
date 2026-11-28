"""TP5 : entraînement journalisé dans MLflow, promotion au registre, prédiction par le registre.

Chaque test travaille dans une base MLflow temporaire : la vraie base mlflow.db n'est jamais touchée.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

mlflow = pytest.importorskip("mlflow")
pytest.importorskip("yaml")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import promote  # noqa: E402
import train  # noqa: E402

POSITIFS = ["livraison rapide produit conforme", "très satisfait je recommande",
            "excellent rapport qualité prix", "service impeccable très satisfait"]
NEGATIFS = ["produit cassé service injoignable", "commande jamais reçue à fuir",
            "notice incompréhensible pièces manquantes", "très déçu produit cassé"]


@pytest.fixture
def espace(tmp_path, monkeypatch):
    """Données préparées, sorties et base MLflow, toutes dans un dossier temporaire."""
    prepare = tmp_path / "prepared"
    prepare.mkdir()
    lignes = [(t, "positive") for t in POSITIFS] + [(t, "negative") for t in NEGATIFS]
    df = pd.DataFrame(lignes * 3, columns=["review", "label"])
    df.to_csv(prepare / "train.csv", index=False)
    pd.DataFrame(lignes, columns=["review", "label"]).to_csv(prepare / "test.csv", index=False)
    params = tmp_path / "params.yaml"
    params.write_text("train:\n  seed: 42\n  ngram_max: 2\n  min_df: 1\n", encoding="utf-8")
    monkeypatch.setattr(train, "PREPARE", prepare)
    monkeypatch.setattr(train, "PARAMS", params)
    monkeypatch.setattr(train, "MODELE", tmp_path / "models" / "sentiment.joblib")
    monkeypatch.setattr(train, "METRIQUES", tmp_path / "models" / "metrics.json")
    monkeypatch.delenv("MLFLOW_RUN_ID", raising=False)
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.create_experiment(train.EXPERIENCE, artifact_location=(tmp_path / "artefacts").as_uri())
    yield tmp_path
    mlflow.set_tracking_uri(None)


def dernier_run():
    return mlflow.search_runs(experiment_names=[train.EXPERIENCE], order_by=["start_time DESC"]).iloc[0]


def test_run_termine_avec_params_et_metrique(espace):
    assert train.main_prepared(None) == 0
    run = dernier_run()
    assert run["status"] == "FINISHED"
    assert run["params.ngram_max"] == "2" and run["params.min_df"] == "1"
    assert 0 <= run["metrics.f1_macro"] <= 1
    assert run["tags.mlflow.runName"] == "tfidf-logreg-ngram2"


def test_metrics_json_coherent_avec_le_run(espace):
    train.main_prepared(None)
    metriques = json.loads(train.METRIQUES.read_text(encoding="utf-8"))
    assert metriques["f1_macro"] == pytest.approx(dernier_run()["metrics.f1_macro"])
    assert metriques["ngram_max"] == 2


def test_option_ngram_max_forcee(espace):
    train.main_prepared(3)
    assert dernier_run()["params.ngram_max"] == "3"


def test_modele_journalise_rechargeable(espace):
    train.main_prepared(None)
    modele = mlflow.sklearn.load_model(f"runs:/{dernier_run()['run_id']}/model")
    assert modele.predict(["très satisfait je recommande"])[0] == "positive"


def test_ngram_max_agrandit_le_vocabulaire():
    textes = pd.Series(POSITIFS + NEGATIFS)
    tailles = []
    for n in (1, 2, 3):
        pipeline = train.construire_pipeline(n, 1, 42)
        pipeline.named_steps["tfidf"].fit(textes)
        tailles.append(len(pipeline.named_steps["tfidf"].vocabulary_))
    assert tailles[0] < tailles[1] < tailles[2]


@pytest.mark.parametrize("ngram_max", [0, -1])
def test_construire_pipeline_refuse_ngram_max_inferieur_a_1(ngram_max):
    """Exercice de l'étape 9 : une valeur absurde échoue à la construction, pas au fit."""
    with pytest.raises(ValueError, match="ngram_max doit être >= 1"):
        train.construire_pipeline(ngram_max, 2, 42)


def test_promotion_acceptee_pose_l_alias(espace):
    train.main_prepared(1)
    train.main_prepared(2)
    meilleur = mlflow.search_runs(experiment_names=[train.EXPERIENCE],
                                  order_by=["metrics.f1_macro DESC"]).iloc[0]
    promu, message = promote.promouvoir(0.0)
    assert promu and message.startswith("Promu : version 1")
    version = mlflow.MlflowClient().get_model_version_by_alias(promote.NOM_MODELE, promote.ALIAS)
    assert version.run_id == meilleur["run_id"]


def test_refus_sous_le_seuil_sans_alias(espace):
    train.main_prepared(None)
    promu, message = promote.promouvoir(1.01)
    assert not promu and message.startswith("Refusé : F1")
    assert mlflow.MlflowClient().search_registered_models() == []


def test_refus_sans_aucun_run(espace):
    promu, message = promote.promouvoir(0.5)
    assert not promu and "Aucun run" in message


def test_prediction_par_le_registre(espace, monkeypatch):
    import predict

    train.main_prepared(None)
    promote.promouvoir(0.0)
    modele = predict.charger_registre()
    assert predict.predire(modele, ["très satisfait je recommande", "très déçu produit cassé"]) == [
        "positive", "negative"]
