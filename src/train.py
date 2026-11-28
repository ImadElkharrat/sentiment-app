#!/usr/bin/env python
"""Entraîne et sauvegarde le modèle de sentiment.

Usage :
  python src/train.py              # jeu de démonstration (data/demo_reviews.csv)
  python src/train.py --allocine   # vrai jeu public : 20 000 avis Allociné
  python src/train.py --prepared   # TP5 : data/prepared/, params.yaml, run MLflow
  python src/train.py --prepared --ngram-max 3   # TP5 : un paramètre forcé (MLproject)

Produit : models/sentiment.joblib et models/metrics.json
"""
import argparse
import json
import os
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "demo_reviews.csv"
URL_ALLOCINE = (
    "https://huggingface.co/datasets/tblard/allocine/resolve/main/"
    "allocine/validation-00000-of-00001.parquet"
)
PREPARE = RACINE / "data" / "prepared"
PARAMS = RACINE / "params.yaml"
EXPERIENCE = "sentiment-app"
MODELE = RACINE / "models" / "sentiment.joblib"
METRIQUES = RACINE / "models" / "metrics.json"
SEUIL_F1 = 0.85
GRAINE = 42


def charger(allocine: bool) -> tuple[pd.DataFrame, str]:
    if allocine:
        df = pd.read_parquet(URL_ALLOCINE)
        df["label"] = df["label"].map({0: "negative", 1: "positive"})
        return df[["review", "label"]].dropna(), "allocine"
    if not DEMO.exists():
        raise SystemExit("data/demo_reviews.csv absent : lancez d'abord python src/make_demo.py")
    return pd.read_csv(DEMO), "demo"


def construire_pipeline(ngram_max: int = 2, min_df: int = 2, seed: int = GRAINE) -> Pipeline:
    """Vectoriseur et modèle dans un seul objet : la même transformation
    s'applique forcément à l'entraînement et en production."""
    # Refusé tout de suite : sinon l'erreur n'apparaît qu'au fit, loin du paramètre fautif.
    if ngram_max < 1:
        raise ValueError(f"ngram_max doit être >= 1 (reçu : {ngram_max})")
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, ngram_max), min_df=min_df, sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
    ])


def entrainer(train: pd.DataFrame, test: pd.DataFrame, ngram_max: int, min_df: int,
              seed: int) -> tuple[Pipeline, dict]:
    """Entraîne sur train, mesure sur test ; renvoie le pipeline et le rapport de classification."""
    pipeline = construire_pipeline(ngram_max, min_df, seed)
    pipeline.fit(train["review"], train["label"])
    rapport = classification_report(test["label"], pipeline.predict(test["review"]),
                                    output_dict=True, zero_division=0)
    return pipeline, rapport


def ecrire_sorties(pipeline: Pipeline, metriques: dict) -> None:
    MODELE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODELE)
    METRIQUES.write_text(json.dumps(metriques, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main_prepared(ngram_force: int | None) -> int:
    """TP5 : données de data/prepared/, réglages de params.yaml, un run MLflow par exécution."""
    import mlflow
    import mlflow.sklearn
    import yaml

    if not (PREPARE / "train.csv").exists():
        raise SystemExit("data/prepared/ absent : lancez python src/prepare.py (ou dvc repro)")
    params = yaml.safe_load(PARAMS.read_text(encoding="utf-8"))["train"]
    if ngram_force is not None:
        params["ngram_max"] = ngram_force
    train = pd.read_csv(PREPARE / "train.csv")
    test = pd.read_csv(PREPARE / "test.csv")
    pipeline, rapport = entrainer(train, test, params["ngram_max"], params["min_df"], params["seed"])
    f1 = round(rapport["macro avg"]["f1-score"], 4)
    ecrire_sorties(pipeline, {
        "source": "demo-prepared",
        "date": date.today().isoformat(),
        "n_train": len(train),
        "n_test": len(test),
        "ngram_max": params["ngram_max"],
        "f1_macro": f1,
        "accuracy": round(rapport["accuracy"], 4),
        "recall_negative": round(rapport["negative"]["recall"], 4),
        "seuil_f1": SEUIL_F1,
    })

    # Lancé par « mlflow run », le run existe déjà (MLFLOW_RUN_ID) : on le complète.
    if os.environ.get("MLFLOW_RUN_ID"):
        contexte = mlflow.start_run()
    else:
        mlflow.set_experiment(EXPERIENCE)
        contexte = mlflow.start_run(run_name=f"tfidf-logreg-ngram{params['ngram_max']}")
    with contexte as run:
        for cle in ("seed", "ngram_max", "min_df"):
            mlflow.log_param(cle, params[cle])
        mlflow.log_metric("f1_macro", f1)
        mlflow.log_artifact(str(METRIQUES))
        mlflow.sklearn.log_model(pipeline, artifact_path="model")
    vocabulaire = len(pipeline.named_steps["tfidf"].vocabulary_)
    print(f"train : {len(train)} avis, test : {len(test)} avis, vocabulaire : {vocabulaire} termes")
    print(f"F1 macro (test) : {f1:.4f} | run MLflow : {run.info.run_id}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocine", action="store_true", help="utiliser le jeu public Allociné")
    parser.add_argument("--prepared", action="store_true",
                        help="TP5 : data/prepared/, params.yaml et journal MLflow")
    parser.add_argument("--ngram-max", type=int, default=None, help="TP5 : force train.ngram_max")
    args = parser.parse_args()
    if args.prepared or args.ngram_max is not None:
        return main_prepared(args.ngram_max)

    df, source = charger(args.allocine)
    print(f"Source : {source}, {len(df)} avis ({(df.label == 'negative').sum()} négatifs)")

    # Découper AVANT toute transformation : sinon le jeu de test fuite dans l'entraînement
    X_train, X_test, y_train, y_test = train_test_split(
        df["review"], df["label"], test_size=0.2, random_state=GRAINE, stratify=df["label"]
    )
    print(f"{len(X_train)} avis d'entraînement, {len(X_test)} de test")

    pipeline = construire_pipeline()
    pipeline.fit(X_train, y_train)
    print(f"Vocabulaire : {len(pipeline.named_steps['tfidf'].vocabulary_)} termes")

    rapport = classification_report(y_test, pipeline.predict(X_test), output_dict=True, zero_division=0)
    f1 = rapport["macro avg"]["f1-score"]
    print(f"F1 macro sur le jeu de test : {f1:.3f} (seuil {SEUIL_F1})")

    MODELE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODELE)
    METRIQUES.write_text(json.dumps({
        "source": source,
        "date": date.today().isoformat(),
        "n_train": len(X_train),
        "n_test": len(X_test),
        "f1_macro": round(f1, 4),
        "accuracy": round(rapport["accuracy"], 4),
        "recall_negative": round(rapport["negative"]["recall"], 4),
        "seuil_f1": SEUIL_F1,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Modèle : {MODELE.relative_to(RACINE)}")
    print(f"Métriques : {METRIQUES.relative_to(RACINE)} (versionné dans Git, contrairement au modèle)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
