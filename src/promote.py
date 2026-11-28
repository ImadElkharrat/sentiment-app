#!/usr/bin/env python
"""Promeut le meilleur run MLflow au registre, sous l'alias « champion » (TP5).

Usage :
  $env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"
  python src/promote.py
Code de retour : 0 si un modèle est promu, 1 si le meilleur F1 est sous promote.min_f1.
"""
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]
EXPERIENCE = "sentiment-app"
NOM_MODELE = "sentiment"
ALIAS = "champion"


def promouvoir(min_f1: float, experience: str = EXPERIENCE) -> tuple[bool, str]:
    """Cherche le run terminé au meilleur f1_macro, parmi TOUS les runs de l'expérience.

    Au-dessus du seuil : enregistre son modèle et pose l'alias. Sinon : ne touche à rien.
    """
    import mlflow
    from mlflow import MlflowClient

    runs = mlflow.search_runs(
        experiment_names=[experience],
        filter_string="attributes.status = 'FINISHED' and metrics.f1_macro >= 0",
        order_by=["metrics.f1_macro DESC"],
        max_results=1,
    )
    if runs.empty:
        return False, f"Aucun run terminé dans l'expérience {experience} : lancez dvc repro"
    meilleur = runs.iloc[0]
    run_id, f1 = meilleur["run_id"], float(meilleur["metrics.f1_macro"])
    if f1 < min_f1:
        return False, f"Refusé : F1 {f1:.4f} < seuil {min_f1} (run {run_id})"

    version = mlflow.register_model(f"runs:/{run_id}/model", NOM_MODELE)
    MlflowClient().set_registered_model_alias(NOM_MODELE, ALIAS, version.version)
    return True, f"Promu : version {version.version} (F1 {f1:.4f}, run {run_id})"


def main() -> int:
    params = yaml.safe_load((RACINE / "params.yaml").read_text(encoding="utf-8"))
    promu, message = promouvoir(float(params["promote"]["min_f1"]))
    print(message)
    return 0 if promu else 1


if __name__ == "__main__":
    raise SystemExit(main())
