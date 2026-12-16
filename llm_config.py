"""Single place to configure the LLM. Lazy: importing the app never fails because of a missing key."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@lru_cache(maxsize=1)
def get_llm(temperature: float = 0.2):
    from crewai import LLM
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("MODEL")
    if not api_key or not model:
        raise RuntimeError("LLM is not configured: set GEMINI_API_KEY and MODEL in .env")
    return LLM(model=model, api_key=api_key, temperature=temperature)
