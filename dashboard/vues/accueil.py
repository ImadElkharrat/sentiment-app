import streamlit as st

from dashboard import commun

st.header("Accueil")
st.caption("État des services, relu à chaque chargement (F5).")
c1, c2, c3, c4 = st.columns(4)
commun.carte(c1, "API sentiment", "sentiment", commun.etat_sentiment())
commun.carte(c2, "API RAG", "rag", commun.etat_rag())
commun.carte(c3, "Ollama", "ollama", commun.etat_ollama())
commun.carte(c4, "MLflow", "mlflow", commun.etat_mlflow())
st.info("Pour ajouter un document au corpus : onglet Corpus de l'assistant, http://localhost:8502.")
