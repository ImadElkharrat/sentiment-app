import time

import httpx
import pandas as pd
import streamlit as st

from dashboard import commun

VERDICTS = {"POSITIVE": "Avis positif", "NEGATIVE": "Avis négatif", "INDETERMINE": "Je ne sais pas"}


def predire(texte: str) -> dict:
    debut = time.perf_counter()
    try:
        r = httpx.post(commun.adresse("sentiment") + "/predict", json={"text": texte}, timeout=10)
    except httpx.HTTPError:
        return {"verdict": "API injoignable", "confiance": None, "latence_ms": None}
    latence = round((time.perf_counter() - debut) * 1000)
    if r.status_code == 200:
        d = r.json()
        return {"verdict": VERDICTS.get(d["label"], d["label"]), "confiance": d["score"], "latence_ms": latence}
    if r.status_code == 422:
        return {"verdict": "Texte refusé", "confiance": None, "latence_ms": latence}
    return {"verdict": f"Erreur {r.status_code}", "confiance": None, "latence_ms": latence}


st.header("Sentiment")
avis, lot = st.tabs(["Un avis", "Un fichier CSV"])
with avis:
    texte = st.text_area("Avis client", "Livraison rapide, produit conforme, très satisfait")
    if st.button("Analyser"):
        r = predire(texte)
        c1, c2, c3 = st.columns(3)
        c1.metric("Verdict", r["verdict"])
        c2.metric("Confiance", "-" if r["confiance"] is None else f"{r['confiance']:.0%}")
        c3.metric("Latence", "-" if r["latence_ms"] is None else f"{r['latence_ms']} ms")
with lot:
    fichier = st.file_uploader("CSV avec une colonne text", type="csv")
    if fichier is not None:
        df = pd.read_csv(fichier)
        if "text" not in df.columns:
            st.error("Colonne text absente du fichier.")
        else:
            resultats = pd.DataFrame([predire(str(t)) for t in df["text"]])
            sortie = pd.concat([df, resultats], axis=1)
            st.dataframe(sortie, use_container_width=True)
            st.write(resultats["verdict"].value_counts().to_dict())
            st.download_button("Télécharger les résultats", sortie.to_csv(index=False),
                               file_name="resultats.csv", mime="text/csv")
