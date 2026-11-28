#!/usr/bin/env python
"""Nettoie, dédoublonne et découpe les avis (TP5, étape prepare du pipeline DVC).

Usage :
  python src/prepare.py data/demo_reviews.csv
Produit : data/prepared/train.csv et data/prepared/test.csv
"""
import sys
from pathlib import Path

import pandas as pd
import yaml
from sklearn.model_selection import train_test_split

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "data" / "prepared"


def nettoyer(df: pd.DataFrame) -> pd.DataFrame:
    """Retire les avis vides et les doublons ; un même texte à deux étiquettes est écarté."""
    df = df[["review", "label"]].dropna().copy()
    df["review"] = df["review"].astype(str).str.strip()
    df = df[df["review"] != ""]
    contradictoires = df.groupby("review")["label"].nunique()
    df = df[~df["review"].isin(contradictoires[contradictoires > 1].index)]
    return df.drop_duplicates(subset="review").reset_index(drop=True)


def preparer(df: pd.DataFrame, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Découpage stratifié : la même proportion de chaque étiquette dans les deux jeux."""
    propre = nettoyer(df)
    train, test = train_test_split(propre, test_size=test_size, random_state=seed,
                                   stratify=propre["label"])
    return train.reset_index(drop=True), test.reset_index(drop=True)


def main() -> int:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "data" / "demo_reviews.csv"
    params = yaml.safe_load((RACINE / "params.yaml").read_text(encoding="utf-8"))["prepare"]
    brut = pd.read_csv(source)
    train, test = preparer(brut, params["test_size"], params["seed"])
    SORTIE.mkdir(parents=True, exist_ok=True)
    train.to_csv(SORTIE / "train.csv", index=False)
    test.to_csv(SORTIE / "test.csv", index=False)
    print(f"{len(brut)} avis lus, {len(brut) - len(train) - len(test)} retirés (vides ou doublons)")
    print(f"train : {len(train)} avis, test : {len(test)} avis -> {SORTIE.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
