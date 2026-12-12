"""T1 : deux appels au modèle de langage, avec latence et tokens."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm.client import LLMConfig, question_simple  # noqa: E402

config = LLMConfig.depuis_env()
print(f"modèle : {config.model} | serveur : {config.base_url} | local : {config.local}")
for question in ("Qu'est-ce qu'une image Docker ?", "À quoi sert un fichier requirements.txt ?"):
    r = question_simple(question, config=config)
    print(f"\n> {question}\n{r.texte.strip()}")
    print(f"[{r.latence_s} s | prompt_tokens {r.prompt_tokens} | completion_tokens {r.completion_tokens}]")
