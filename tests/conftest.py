import contextlib
from pathlib import Path

import pytest

# TP7 : sous Windows, ChromaDB plante (access violation) si PyArrow, importe par MLflow, est charge avant
# lui dans le meme processus. On charge donc sa partie native en premier. Absente en CI : sans effet.
with contextlib.suppress(ImportError):
    import chromadb_rust_bindings  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def cadrage_dir(root: Path) -> Path:
    return root / "docs" / "cadrage"
