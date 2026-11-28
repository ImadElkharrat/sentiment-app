#!/usr/bin/env python
"""Prédire depuis la ligne de commande, par l'un des deux chemins (TP5).

  python src/predict.py "avis 1" "avis 2"              # fichier local models/sentiment.joblib
  python src/predict.py --registre "avis 1" "avis 2"   # registre MLflow : models:/sentiment@champion

La fonction predict() reste celle du paquet (TP2, puis TP6) : « from predict import predict »
continue de fonctionner. Le chemin --registre demande MLFLOW_TRACKING_URI.
"""
import argparse

from sentiment_app.predict import (  # noqa: F401  (réexportés pour les anciens imports)
    MODELE,
    Resultat,
    charger_modele,
    chemin_modele,
    predict,
)

URI_REGISTRE = "models:/sentiment@champion"


def charger():
    """Le modèle du fichier local (models/sentiment.joblib, ou SENTIMENT_MODELE)."""
    return charger_modele()


def charger_registre():
    """Le modèle désigné par l'alias champion du registre MLflow."""
    import mlflow.sklearn

    return mlflow.sklearn.load_model(URI_REGISTRE)


def predire(modele, textes: list[str]) -> list[str]:
    """Une étiquette par texte."""
    return [str(etiquette) for etiquette in modele.predict(textes)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classer des avis.")
    parser.add_argument("--registre", action="store_true", help=f"charger {URI_REGISTRE}")
    parser.add_argument("textes", nargs="+", help="un ou plusieurs avis")
    args = parser.parse_args(argv)
    modele = charger_registre() if args.registre else charger()
    for etiquette, texte in zip(predire(modele, args.textes), args.textes, strict=True):
        print(f"{etiquette}\t{texte}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
