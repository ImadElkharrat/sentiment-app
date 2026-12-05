"""Test de réception du déploiement Docker Compose du TP6."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout.strip()


def http(url: str, text: str | None = None) -> tuple[int, str]:
    data = None if text is None else json.dumps({"text": text}).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except HTTPError as error:
        return error.code, error.read().decode("utf-8")


def publier_port(services: dict, service: str, port: int) -> str:
    mapping = next(p for p in services[service]["ports"] if p["target"] == port)
    return f"http://127.0.0.1:{mapping['published']}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="Garde la pile démarrée.")
    parser.add_argument("--no-build", action="store_true", help="Réutilise les images locales.")
    options = parser.parse_args()
    reussis = 0
    demarrage_tente = False
    nettoyage_ok = True

    def verifier(description: str, condition: bool, detail: str = "") -> None:
        nonlocal reussis
        if not condition:
            raise RuntimeError(f"{description} — {detail}")
        reussis += 1
        print(f"[OK] {description}" + (f" — {detail}" if detail else ""), flush=True)

    try:
        services = json.loads(compose("config", "--format", "json"))["services"]
        api = publier_port(services, "api", 8000)
        ui = publier_port(services, "ui", 8501)
        demarrage_tente = True
        compose("up", "-d", "--wait", "--wait-timeout", "90",
                "--no-build" if options.no_build else "--build", "api", "ui")
        verifier("API et interface démarrées et saines", True)

        code, corps = http(f"{api}/health")
        verifier("GET /health", code == 200, f"HTTP {code}")
        sante = json.loads(corps)
        verifier("Modèle monté chargé",
                 sante.get("status") == "OK" and "/models/model.joblib" in sante.get("model", ""),
                 corps)

        for label, phrase in (
            ("POSITIVE", "Livraison rapide, produit conforme, très satisfait"),
            ("NEGATIVE", "Produit cassé et service injoignable, à fuir"),
        ):
            code, corps = http(f"{api}/predict", phrase)
            prediction = json.loads(corps)
            score = prediction.get("score")
            verifier(f"POST /predict ({label})",
                     code == 200 and prediction.get("label") == label
                     and isinstance(score, (int, float)) and 0 <= score <= 1, corps)

        code, _ = http(f"{api}/predict", "")
        verifier("Texte vide refusé", code == 422, f"HTTP {code}")

        accueil, _ = http(f"{ui}/")
        code, corps = http(f"{ui}/_stcore/health")
        reseau = compose("exec", "-T", "ui", "python", "-c",
                         "from ui.client import creer_session, sante; "
                         "session = creer_session(); print(sante(session).ok)")
        verifier("Streamlit répond et joint l'API par son nom de service",
                 accueil == code == 200 and corps.strip() == "ok" and reseau == "True",
                 f"HTTP {code}, accès à api:8000 : {reseau}")

        uid = compose("exec", "-T", "api", "id", "-u")
        verifier("API lancée avec un utilisateur non root", uid == "10001", f"UID {uid}")
        env_absent = compose("exec", "-T", "api", "python", "-c",
                             "from pathlib import Path; print(not Path('/app/.env').exists())")
        verifier("Fichier .env absent de l'image API", env_absent == "True")
    except (OSError, RuntimeError, ValueError, KeyError, StopIteration) as exc:
        print(f"[ÉCHEC] {exc}", file=sys.stderr)
        if demarrage_tente:
            try:
                print(compose("logs", "--tail", "20", "api", "ui"), file=sys.stderr)
            except (OSError, RuntimeError) as logs_error:
                print(f"Journaux indisponibles : {logs_error}", file=sys.stderr)
    finally:
        if demarrage_tente and not options.keep:
            try:
                compose("down")
                print("Pile arrêtée (docker compose down).")
            except (OSError, RuntimeError) as exc:
                nettoyage_ok = False
                print(f"[ÉCHEC] Arrêt de la pile : {exc}", file=sys.stderr)

    print(f"Résultat : {reussis}/9 vérifications réussies")
    return 0 if reussis == 9 and nettoyage_ok else 1


if __name__ == "__main__":
    sys.exit(main())
