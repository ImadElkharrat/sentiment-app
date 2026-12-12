#!/usr/bin/env python
"""Test de fumée de l'application conteneurisée (TP6) : 9 vérifications de bout en bout.

Usage, depuis la racine du dépôt, Docker démarré :
  python scripts/smoke_test.py            # construit, démarre, vérifie, puis arrête tout
  python scripts/smoke_test.py --keep     # laisse les conteneurs tourner après le test
  python scripts/smoke_test.py --no-build # réutilise les images déjà construites
Code de retour : 0 si les 9 vérifications passent, 1 sinon.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
API = f"http://localhost:{os.environ.get('API_PORT', '8000')}"
UI = f"http://localhost:{os.environ.get('UI_PORT', '8501')}"


def compose(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], cwd=RACINE, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def http(methode: str, url: str, corps: dict | None = None) -> tuple[int, str]:
    donnees = json.dumps(corps).encode() if corps is not None else None
    requete = urllib.request.Request(url, data=donnees, method=methode,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            return reponse.status, reponse.read().decode()
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read().decode()
    except (urllib.error.URLError, OSError) as erreur:  # service injoignable : KO lisible, pas un plantage
        return 0, f"injoignable : {erreur}"


def verifications(build: bool):
    demarrage = compose("up", "-d", "--wait", *(["--build"] if build else []))
    yield "api et ui démarrent et deviennent healthy (--wait)", demarrage.returncode == 0, \
        demarrage.stderr.strip()[-300:]

    etat = compose("ps", "--format", "{{.Service}}={{.Health}}").stdout.split()
    yield "contrôle de santé de l'api : healthy", "api=healthy" in etat, " ".join(etat)

    code, texte = http("GET", f"{API}/health")
    yield "GET /health répond 200 et OK", code == 200 and '"OK"' in texte, texte[:120]

    code, texte = http("POST", f"{API}/predict", {"text": "Excellent produit je recommande vivement"})
    yield "POST /predict classe un avis positif", code == 200 and "POSITIVE" in texte, texte[:120]

    code, texte = http("POST", f"{API}/predict", {"text": "Produit cassé et service injoignable, à fuir"})
    yield "POST /predict classe un avis négatif", code == 200 and "NEGATIVE" in texte, texte[:120]

    code, texte = http("POST", f"{API}/predict", {"text": "   "})
    yield "POST /predict refuse un texte d'espaces (422)", code == 422, f"code {code}"

    code, texte = http("GET", f"{UI}/_stcore/health")
    yield "l'interface Streamlit répond", code == 200 and texte.strip() == "ok", texte[:60]

    uid = compose("exec", "-T", "api", "id", "-u").stdout.strip()
    yield "l'api ne tourne pas en root (uid 10001)", uid == "10001", f"uid {uid}"

    contenu = compose("exec", "-T", "api", "sh", "-c",
                      "ls -a /app; test -e /app/.env && echo ENV_PRESENT; ls /app/models 2>/dev/null").stdout
    lu = "sentiment_app" in contenu  # sinon la commande n'a pas tourné : rien n'est prouvé
    propre = lu and "ENV_PRESENT" not in contenu and ".joblib" not in contenu
    yield "l'image ne contient ni .env ni modèle (volume /models)", propre, contenu.replace("\n", " ")[:120]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", action="store_true", help="ne pas arrêter les conteneurs à la fin")
    parser.add_argument("--no-build", action="store_true", help="ne pas reconstruire les images")
    args = parser.parse_args()
    if not (RACINE / "models" / "sentiment.joblib").exists():
        print("models/sentiment.joblib absent : lancez python src/train.py (ou dvc repro) d'abord")
        return 1

    reussis = total = 0
    try:
        for libelle, ok, detail in verifications(build=not args.no_build):
            total += 1
            reussis += ok
            print(f"[{'OK ' if ok else 'KO '}] {total}. {libelle}" + ("" if ok else f"  -> {detail}"))
    finally:
        if not args.keep:
            compose("down")
    print(f"\n{reussis}/{total} vérifications réussies")
    return 0 if reussis == total == 9 else 1


if __name__ == "__main__":
    sys.exit(main())
