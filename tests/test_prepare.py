"""TP5 : nettoyage, dédoublonnage et découpage stratifié (src/prepare.py)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
pytest.importorskip("yaml")
from prepare import nettoyer, preparer  # noqa: E402


def avis(lignes):
    return pd.DataFrame(lignes, columns=["review", "label"])


def test_retire_vides_et_blancs():
    df = nettoyer(avis([("bien", "positive"), ("", "negative"), ("   ", "negative"), (None, "positive")]))
    assert df["review"].tolist() == ["bien"]


def test_retire_les_doublons():
    df = nettoyer(avis([("bien", "positive"), ("bien", "positive"), (" bien ", "positive")]))
    assert len(df) == 1


def test_ecarte_un_texte_a_deux_etiquettes():
    df = nettoyer(avis([("moyen", "positive"), ("moyen", "negative"), ("nul", "negative")]))
    assert df["review"].tolist() == ["nul"]


def jeu(n=40):
    return avis([(f"avis {i}", "positive" if i % 2 else "negative") for i in range(n)])


def test_decoupage_sans_recouvrement():
    train, test = preparer(jeu(), 0.25, 42)
    assert not set(train["review"]) & set(test["review"])
    assert len(train) + len(test) == 40


def test_decoupage_stratifie():
    train, test = preparer(jeu(), 0.25, 42)
    assert test["label"].value_counts().to_dict() == {"positive": 5, "negative": 5}


def test_decoupage_reproductible():
    a, _ = preparer(jeu(), 0.25, 42)
    b, _ = preparer(jeu(), 0.25, 42)
    assert a.equals(b)
