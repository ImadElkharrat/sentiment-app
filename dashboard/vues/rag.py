import streamlit as st

from dashboard import commun
from ui import rag_api

st.header("Assistant RAG")
question = st.text_input("Question sur le cours", "Quelle commande rejoue le pipeline DVC ?")
if st.button("Demander"):
    with st.spinner("Réponse du modèle (30 s à 2 min sur ce poste)..."):
        r = rag_api.demander(question, base=commun.adresse("rag"))
    if not r.ok:
        st.warning(r.message)
    else:
        d = r.donnees
        (st.warning if d["hors_corpus"] else st.success)(d["reponse"])
        st.caption(f"Modèle appelé : {'oui' if d['llm_appele'] else 'non (seuil)'} · {d['latence_s']} s")
        for c in d["citations"]:
            st.markdown(f"- `{c['source']}` · {c['section']}\n\n  > {c['extrait']}")
        if d["citations_rejetees"]:
            st.error(f"{len(d['citations_rejetees'])} citation(s) inventée(s), retirée(s).")
        st.dataframe([{"score": p["score"], "source": p["source"], "section": p["section"]}
                      for p in d["passages"]], use_container_width=True)
