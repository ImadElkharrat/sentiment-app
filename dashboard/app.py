"""Tableau de bord (TP7) : l'état des services, le sentiment et l'assistant RAG.

Lancer, l'API tournant déjà :  python -m streamlit run dashboard/app.py --server.port 8503
Il n'écrit rien : les documents s'ajoutent dans l'onglet Corpus de l'assistant (8502).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pour importer dashboard.* et ui.*

import streamlit as st  # noqa: E402

from dashboard import commun  # noqa: E402

st.set_page_config(page_title="Tableau de bord sentiment-app", page_icon="📊", layout="wide")
VUES = Path(__file__).resolve().parent / "vues"
page = st.navigation([
    st.Page(str(VUES / "accueil.py"), title="Accueil", icon="🏠", default=True),
    st.Page(str(VUES / "sentiment.py"), title="Sentiment", icon="💬"),
    st.Page(str(VUES / "rag.py"), title="Assistant RAG", icon="📚"),
])
commun.barre_laterale()
page.run()
