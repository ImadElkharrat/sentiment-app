"""Vérifie le poste avant le TP7 : sept points, P1 à P7. N'écrit rien.

  python verif_tp7.py
"""
import os
import shutil
import sys
import time
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

RACINE = Path(__file__).resolve().parent
PAQUETS = ["openai", "python-dotenv", "pydantic", "sentence-transformers", "chromadb", "httpx", "torch"]


def p1() -> str:
    assert sys.version_info >= (3, 10), "Python 3.10 ou plus"
    assert (RACINE / "api").is_dir() and Path.cwd() == RACINE, "à lancer depuis la racine du dépôt"
    assert sys.prefix != sys.base_prefix, "environnement virtuel non activé"
    return f"Python {sys.version.split()[0]}, environnement virtuel actif"


def p2() -> str:
    versions, absents = [], []
    for paquet in PAQUETS:
        try:
            versions.append(f"{paquet} {version(paquet)}")
        except PackageNotFoundError:
            absents.append(paquet)
    assert not absents, f"absents : {', '.join(absents)} (pip install -r requirements-rag.txt)"
    return ", ".join(versions)


def p3() -> str:
    import httpx

    from llm.client import LLMConfig

    url = LLMConfig.depuis_env().base_url
    code = httpx.get(f"{url}/models", timeout=5).status_code
    assert code == 200, f"{url} répond {code} : /v1 est-il dans LLM_BASE_URL ?"
    return f"Ollama répond sur {url}"


def p4() -> str:
    import httpx

    from llm.client import LLMConfig

    config = LLMConfig.depuis_env()
    modeles = [m["id"] for m in httpx.get(f"{config.base_url}/models", timeout=5).json()["data"]]
    assert config.model in modeles, f"{config.model} absent : ollama pull {config.model}"
    return f"{config.model} présent"


def p5() -> str:
    import json

    from llm.client import chat

    debut = time.perf_counter()
    texte = chat([{"role": "user", "content": 'Réponds par le JSON {"ok": true}'}], json_mode=True).texte
    assert isinstance(json.loads(texte), dict), f"JSON inattendu : {texte[:80]}"
    return f"génération JSON en {time.perf_counter() - debut:.1f} s"


def p6() -> str:
    os.environ["HF_HUB_OFFLINE"] = "1"  # le modèle doit déjà être sur le disque
    from rag.embeddings import encoder

    question, proche, loin = encoder(["Comment lancer un conteneur ?", "docker run démarre un conteneur",
                                      "La recette de la tarte aux pommes"])
    a = sum(x * y for x, y in zip(question, proche, strict=True))
    b = sum(x * y for x, y in zip(question, loin, strict=True))
    assert a > b, f"similarités incohérentes : {a:.2f} et {b:.2f}"
    return f"embeddings sans réseau, dimension {len(question)}, proche {a:.2f} > loin {b:.2f}"


def p7() -> str:
    libre = shutil.disk_usage(RACINE).free / 1e9
    assert libre > 2, f"{libre:.1f} Go libres, il en faut 2"
    return f"{libre:.0f} Go libres"


def main() -> int:
    points: list[tuple[str, Callable[[], str]]] = [
        ("Python et dossier", p1), ("bibliothèques", p2), ("serveur Ollama", p3), ("modèle de langage", p4),
        ("génération", p5), ("embeddings", p6), ("espace disque", p7)]
    reussis = 0
    for i, (nom, verifier) in enumerate(points, 1):
        try:
            print(f"P{i} OK     {nom} : {verifier()}")
            reussis += 1
        except Exception as erreur:
            print(f"P{i} ÉCHEC  {nom} : {str(erreur)[:200] or type(erreur).__name__}")
    print(f"\n{reussis}/7")
    return 0 if reussis == 7 else 1


if __name__ == "__main__":
    raise SystemExit(main())
