"""Application de secours du TP7 : le RAG seul, sans l'API de sentiment.

Lancer : uvicorn api.rag_main:app --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.rag_router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    from rag.generate import RagPipeline

    app.state.rag = RagPipeline()
    yield


app = FastAPI(title="RAG du cours", version="1.0.0", lifespan=lifespan)
app.include_router(router)
