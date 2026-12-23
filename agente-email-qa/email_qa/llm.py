"""Client per endpoint compatibili con l'API OpenAI Chat Completions (Ollama, Azure OpenAI v1, OpenAI)."""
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
        self.send_temperature = True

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
        body = {"model": self.model, "messages": messages}
        if self.send_temperature:
            body["temperature"] = temperature
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        r = self._post(body)
        if r.status_code == 400 and "temperature" in body and "temperature" in self._error_detail(r).lower():
            # i modelli di ragionamento (per esempio la famiglia GPT-5) accettano solo la temperatura predefinita
            self.send_temperature = False
            r = self._post({k: v for k, v in body.items() if k != "temperature"})
        if r.status_code != 200:
            detail = self._error_detail(r)
            raise LLMError(f"Risposta del modello non valida (HTTP {r.status_code})" + (f": {detail}" if detail else "."))
        try:
            return r.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("Formato di risposta del modello inatteso.") from exc

    def _post(self, body: dict):
        try:
            return self.session.post(f"{self.base_url}/chat/completions", json=body, headers=self._headers(),
                                     timeout=self.timeout)
        except requests.RequestException as exc:
            raise LLMError(f"Modello non raggiungibile ({type(exc).__name__}): {self.base_url}") from exc

    def _error_detail(self, r) -> str:
        """Messaggio d'errore del servizio (breve, senza la chiave) per capire cosa correggere nella configurazione."""
        try:
            data = r.json()
        except ValueError:
            data = None
        msg = ""
        if isinstance(data, dict):
            err = data.get("error")
            msg = err.get("message", "") if isinstance(err, dict) else (err if isinstance(err, str) else data.get("message", ""))
        text = " ".join(str(msg or getattr(r, "text", "") or "").split())[:300]
        return text.replace(self.api_key, "[REDACTED]") if len(self.api_key or "") >= 8 else text
