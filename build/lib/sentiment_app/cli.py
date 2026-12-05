"""Commande « sentiment »."""
import argparse
import json
import sys

from sentiment_app import __version__
from sentiment_app.predict import predict


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog="sentiment")
    parser.add_argument("--version", action="version", version=f"sentiment-app {__version__}")
    parser.add_argument("--json", action="store_true", help="sortie JSON")
    parser.add_argument("texte", nargs="*")
    args = parser.parse_args(arguments)

    texte_parts = args.texte
    if texte_parts and texte_parts[0] == "serve":
        import uvicorn

        uvicorn.run("api.main:app", host="127.0.0.1", port=8000, log_level="info")
        return 0
    if texte_parts and texte_parts[0] == "predict":
        texte_parts = texte_parts[1:]

    texte = " ".join(texte_parts).strip()
    if not texte:
        print("erreur : texte vide", file=sys.stderr)
        return 2

    try:
        resultat = predict(texte)
    except (FileNotFoundError, ValueError) as error:
        print(f"erreur : {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False))
    else:
        print(f"{resultat['label']} (confiance {resultat['score']:.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
