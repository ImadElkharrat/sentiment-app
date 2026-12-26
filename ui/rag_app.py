"""Assistant du cours (TP7) : onglets Interroger et Corpus.

Lancer, l'API tournant déjà avec le RAG :  python -m streamlit run ui/rag_app.py --server.port 8502
À n'utiliser qu'en localhost : l'onglet Corpus écrit dans data/corpus (leçon du T8).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pour importer ui.*

import streamlit as st  # noqa: E402

from ui import corpus, rag_api  # noqa: E402

st.set_page_config(page_title="Assistant du cours", page_icon="📚", layout="wide")
st.title("Assistant du cours (RAG local)")

etat = rag_api.stats()
with st.sidebar:
    st.subheader("État")
    if etat.ok:
        st.success("API joignable")
        st.metric("Chunks indexés", etat.donnees["chunks"])
        st.caption(f"Modèle : {etat.donnees['modele_llm']} · seuil {etat.donnees['seuil']}")
        st.caption("Local : oui" if etat.donnees["local"] else "Local : NON, les questions quittent la machine")
        if not etat.donnees["chunks"]:
            st.warning("Index vide : lancer python -m rag.ingest, puis redémarrer l'API.")
    else:
        st.error(etat.message)

interroger, onglet_corpus = st.tabs(["Interroger", "Corpus"])

with interroger:
    with st.form("question"):
        question = st.text_input("Votre question sur le cours")
        col1, col2 = st.columns(2)
        k = col1.slider("Passages fournis au modèle", 1, 8, 4)
        tp = col2.selectbox("Limiter à un TP", ["Tous"] + [f"TP{i}" for i in range(1, 10)])
        envoyer = st.form_submit_button("Demander")
    if envoyer:
        with st.spinner("Recherche, puis réponse du modèle (30 s à 2 min sur ce poste)..."):
            r = rag_api.demander(question, k, None if tp == "Tous" else tp)
        if not r.ok:
            st.warning(r.message)
        else:
            d = r.donnees
            boite = st.warning if d["hors_corpus"] else st.success
            boite(d["reponse"])
            appel = "oui" if d["llm_appele"] else "non (seuil)"
            st.caption(f"Modèle appelé : {appel} · essais : {d['essais']} · {d['latence_s']} s · "
                       f"confiance déclarée : {d['confiance']}")
            if d["citations"]:
                st.markdown("**Citations vérifiées dans les passages**")
                for c in d["citations"]:
                    st.markdown(f"- `{c['source']}` · {c['section']}\n\n  > {c['extrait']}")
            if d["citations_rejetees"]:
                st.error(f"{len(d['citations_rejetees'])} citation(s) inventée(s), retirée(s) par le code.")
            with st.expander("Passages retrouvés"):
                st.dataframe([{"score": p["score"], "source": p["source"], "section": p["section"]}
                              for p in d["passages"]], use_container_width=True)

with onglet_corpus:
    st.caption("Documents de data/corpus. Seuls les .md en UTF-8 sont acceptés ; le numéro de TP "
               "dans le nom (TP8_enonce.md) sert au filtre.")
    st.dataframe([{"document": n, "taille (octets)": t} for n, t in corpus.lister()], use_container_width=True)

    st.subheader("Ajouter ou mettre à jour")
    fichier = st.file_uploader("Document Markdown", type=None, key="fichier")
    chemin = st.text_input("…ou chemin d'un fichier sur ce poste")
    remplacer = st.checkbox("Remplacer s'il existe déjà")
    if st.button("Ajouter et réindexer"):
        try:
            if fichier is not None:
                nom, contenu = fichier.name, fichier.getvalue()
            elif chemin.strip():
                source = Path(chemin.strip().strip('"'))
                nom, contenu = source.name, source.read_bytes()
            else:
                raise corpus.RefusDocument("Choisissez un fichier, ou collez son chemin.")
            cible = corpus.ajouter(nom, contenu, remplacer)
            r = rag_api.reindexer(vider=remplacer)  # un document raccourci laisserait des passages périmés
            if r.ok:
                st.success(f"{cible.name} ajouté dans data/corpus : réindexation terminée "
                           f"({r.donnees['total']} chunks).")
            else:
                st.warning(f"{cible.name} est dans data/corpus, mais l'API ne s'est pas réindexée : "
                           f"{r.message}. Redémarrez-la.")
        except (corpus.RefusDocument, OSError) as erreur:
            st.error(str(erreur))

    st.subheader("Retirer")
    noms = [n for n, _ in corpus.lister()]
    a_retirer = st.selectbox("Document", noms) if noms else None
    if a_retirer and st.button("Retirer et réindexer"):
        try:
            corpus.retirer(a_retirer)
            r = rag_api.reindexer(vider=True)
            st.success(f"{a_retirer} retiré : réindexation terminée.") if r.ok else st.warning(r.message)
        except corpus.RefusDocument as erreur:
            st.error(str(erreur))

    st.subheader("Revérifier le seuil")
    st.caption("À refaire après chaque ajout : un nouveau document change les scores.")
    if st.button("Revérifier le seuil"):
        with st.spinner("Recherche sur les questions de data/eval..."):
            r = rag_api.verifier_seuil()
        if not r.ok:
            st.warning(r.message)
        else:
            d = r.donnees
            st.write({k: d[k] for k in ("rappel@k", "info@k", "score_top_min_in", "score_top_max_out", "seuil")
                      if k in d})
            if d["ok"]:
                st.success("Le seuil est sous la pire question du cours : aucune n'est refusée avant le modèle.")
            else:
                st.error(f"score_top_min_in ({d['score_top_min_in']}) est passé sous RAG_SEUIL "
                         f"({d['seuil']}) : baissez RAG_SEUIL dans .env, puis redémarrez l'API.")
