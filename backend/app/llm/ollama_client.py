import requests
from typing import Optional

from app.config import settings


class OllamaClient:
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None, timeout: int = 180):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout

    def query_ollama(self, prompt: str) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {"model": self.model, "prompt": prompt, "stream": False}
        r = requests.post(url, json=payload, timeout=self.timeout)
        r.raise_for_status()
        data = r.json()
        # response field contains the full text when stream=false
        return data.get("response", "")

    def list_models(self) -> list:
        url = f"{self.base_url}/api/tags"
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json() or {}
        return [m.get("name") for m in data.get("models", [])]


_ollama_singleton: Optional[OllamaClient] = None


def get_ollama() -> OllamaClient:
    global _ollama_singleton
    if _ollama_singleton is None:
        _ollama_singleton = OllamaClient()
    return _ollama_singleton


def query_ollama(prompt: str) -> str:
    return get_ollama().query_ollama(prompt)
