"""Client du modèle de langage (TP7, T1) : Ollama, par son interface compatible OpenAI.

Changer de fournisseur ne demande que de changer .env : LLM_BASE_URL, LLM_API_KEY, LLM_MODEL.
"""
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()  # une variable déjà définie dans la session reste prioritaire sur .env

HOTES_LOCAUX = {"localhost", "127.0.0.1", "::1"}


@dataclass(frozen=True)
class LLMConfig:
    """Les réglages du modèle, lus dans l'environnement."""

    base_url: str
    api_key: str
    model: str
    temperature: float
    max_tokens: int
    timeout: float

    @classmethod
    def depuis_env(cls) -> "LLMConfig":
        return cls(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "qwen2.5:3b"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "512")),
            timeout=float(os.getenv("LLM_TIMEOUT", "120")),
        )

    @property
    def local(self) -> bool:
        """Vrai si le modèle tourne sur cette machine : rien ne la quitte."""
        return urlparse(self.base_url).hostname in HOTES_LOCAUX


@dataclass(frozen=True)
class Reponse:
    """Le texte du modèle et ce qu'il a coûté."""

    texte: str
    latence_s: float
    prompt_tokens: int
    completion_tokens: int


def chat(messages: list[dict[str, str]], config: LLMConfig | None = None,
         json_mode: bool = False) -> Reponse:
    """Envoie une conversation (system, user...) et renvoie la réponse complète."""
    from openai import OpenAI

    config = config or LLMConfig.depuis_env()
    client = OpenAI(base_url=config.base_url, api_key=config.api_key, timeout=config.timeout,
                    max_retries=0)
    options: dict[str, Any] = {"response_format": {"type": "json_object"}} if json_mode else {}
    debut = time.perf_counter()
    sortie = client.chat.completions.create(
        model=config.model, messages=messages, temperature=config.temperature,
        max_tokens=config.max_tokens, **options)
    usage = sortie.usage
    return Reponse(
        texte=sortie.choices[0].message.content or "",
        latence_s=round(time.perf_counter() - debut, 2),
        prompt_tokens=usage.prompt_tokens if usage else 0,
        completion_tokens=usage.completion_tokens if usage else 0,
    )


def question_simple(question: str, consigne: str = "Réponds en français, en deux phrases au plus.",
                    config: LLMConfig | None = None) -> Reponse:
    """Deux messages : system (la consigne) et user (la question)."""
    return chat([{"role": "system", "content": consigne}, {"role": "user", "content": question}], config)
