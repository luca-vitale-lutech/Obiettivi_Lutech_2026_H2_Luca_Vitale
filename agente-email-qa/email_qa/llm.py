"""Client per endpoint compatibili con l'API OpenAI Chat Completions (Ollama, Azure OpenAI v1, GitHub Models, OpenAI)."""
from __future__ import annotations

import requests


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = 180,
                 session: requests.Session | None = None):
        self.base_url = base_url.rstrip("/")
        self.model, self.api_key, self.timeout = model, api_key, timeout
        self.session = session or requests.Session()

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def available(self) -> bool:
        try:
            r = self.session.get(f"{self.base_url}/models", headers=self._headers(), timeout=5)
            return r.status_code < 500
        except requests.RequestException:
            return False

    def chat(self, messages: list, tools: list | None = None, temperature: float = 0.0) -> dict:
        body = {"model": self.model, "messages": messages, "temperature": temperature}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            r = self.session.post(f"{self.base_url}/chat/completions", json=body, headers=self._headers(),
                                  timeout=self.timeout)
        except requests.RequestException as exc:
            raise LLMError(f"Modello non raggiungibile ({type(exc).__name__}): {self.base_url}") from exc
        if r.status_code != 200:
            raise LLMError(f"Risposta del modello non valida (HTTP {r.status_code}).")
        try:
            return r.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("Formato di risposta del modello inatteso.") from exc
