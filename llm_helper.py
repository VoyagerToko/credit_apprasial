# llm_helper.py
"""
Thin wrapper around Ollama (local LLM).
Designed for easy swapping to HuggingFace Inference API later.

Usage:
    from llm_helper import ask_llm
    answer = ask_llm("Summarise these risk flags for a credit appraisal: ...")
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Configuration ──────────────────────────────────────────────────────────────
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "120"))

# Will be set to True once we confirm Ollama is reachable
_ollama_available: bool | None = None


def _check_ollama() -> bool:
    """Ping Ollama server to see if it's up."""
    global _ollama_available
    if _ollama_available is not None:
        return _ollama_available
    try:
        import requests
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        _ollama_available = resp.status_code == 200
    except Exception:
        _ollama_available = False
    return _ollama_available


def ask_llm(
    prompt: str,
    system_prompt: str = "You are a senior credit analyst at an Indian bank. Give concise, professional answers.",
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> str:
    """
    Send a prompt to the configured LLM and return the response text.

    Currently uses Ollama (local). To switch to HuggingFace later,
    only this function needs to change.

    Returns a fallback string if the LLM is unreachable so the rest
    of the pipeline never breaks.
    """

    if not _check_ollama():
        return "[LLM unavailable – Ollama not running. Start it with `ollama serve` and pull a model with `ollama pull llama3`]"

    try:
        import requests

        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=LLM_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "").strip()

    except Exception as e:
        return f"[LLM error: {e}]"


def ask_llm_chat(
    messages: list[dict],
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> str:
    """
    Chat-style interaction (multi-turn).
    messages = [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    """

    if not _check_ollama():
        return "[LLM unavailable – Ollama not running]"

    try:
        import requests

        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=LLM_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "").strip()

    except Exception as e:
        return f"[LLM error: {e}]"


# ── Quick self-test ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"Ollama URL  : {OLLAMA_BASE_URL}")
    print(f"Model       : {OLLAMA_MODEL}")
    print(f"Server up?  : {_check_ollama()}")
    print()
    print(ask_llm("What are the 5 Cs of credit? Answer in 3 bullet points."))
