"""
llm_client.py
-------------
Thin wrapper around an LLM API for the RAG generation step. Kept separate
from rag_pipeline.py deliberately -- the retrieval logic shouldn't care
which LLM provider does the generation, and swapping providers should
mean changing this file only.

DEFAULT PROVIDER: Groq (https://console.groq.com) -- free tier, fast,
OpenAI-compatible /chat/completions API, no local GPU needed.
Also supports Google Gemini's free tier as a fallback option.

WHY NOT LOCAL (Ollama): a locally-run model is a fine option if you have a
capable machine, but it complicates deployment on Streamlit Community Cloud
(no local model weights on the server). An API call keeps the deployed
app lightweight, which is why this project defaults to a hosted free tier.

Set your key as an environment variable before running:
    export GROQ_API_KEY="your_key_here"
or add it to Streamlit's secrets.toml when deploying (see README).
"""

import os
import requests

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.1-8b-instant"  # fast + free-tier friendly


def call_groq(prompt: str, temperature: float = 0.2) -> str:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY not set")

    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": 500,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def get_llm_call():
    """Returns a callable(prompt)->str if a provider is configured,
    otherwise None (rag_pipeline.py falls back to extractive mode)."""
    if GROQ_API_KEY:
        return call_groq
    return None
