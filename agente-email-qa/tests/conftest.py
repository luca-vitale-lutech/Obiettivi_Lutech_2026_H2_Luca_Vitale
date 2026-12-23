"""Fixture e doppioni condivisi dai test (nessuna chiamata di rete reale)."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from email_qa.config import DEFAULTS  # noqa: E402

GOLDEN = ROOT / "esempi" / "golden"
EXAMPLES = ROOT / "esempi"
TEMPLATE = ROOT.parent / "materiali-esercizi" / "template_base.html"


class StubResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code = status
        self._payload = payload if payload is not None else {}
        self.text = text

    def json(self):
        return self._payload

    def close(self):
        pass


class StubSession:
    """Sostituisce requests.Session: le risposte sono accodate per (metodo, frammento di URL)."""

    def __init__(self):
        self.routes = []   # (method, fragment, [responses])
        self.calls = []

    def add(self, method, fragment, *responses):
        self.routes.append([method.upper(), fragment, list(responses)])

    def _answer(self, method, url, **kwargs):
        self.calls.append({"method": method.upper(), "url": url, **kwargs})
        for route in self.routes:
            if route[0] == method.upper() and route[1] in url:
                resp = route[2][0] if len(route[2]) == 1 else route[2].pop(0)
                return resp
        raise AssertionError(f"chiamata non prevista: {method} {url}")

    def request(self, method, url, **kwargs):
        return self._answer(method, url, **kwargs)

    def get(self, url, **kwargs):
        return self._answer("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self._answer("POST", url, **kwargs)

    def put(self, url, **kwargs):
        return self._answer("PUT", url, **kwargs)


@pytest.fixture
def cfg(tmp_path):
    c = copy.deepcopy(DEFAULTS)   # indipendente da un eventuale config.yaml locale
    c["output_dir"] = str(tmp_path / "output")
    c["metrics_dir"] = str(tmp_path / "metrics")
    c["stub_images"] = True
    return c


@pytest.fixture
def stub_session():
    return StubSession()


def tool_call(name, args, call_id="c1"):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


class ScriptedLLM:
    """Modello finto: restituisce in sequenza i messaggi preparati dal test."""

    model = "modello-finto"

    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def chat(self, messages, tools=None, temperature=0.0):
        self.seen.append(messages)
        if not self.script:
            return {"role": "assistant", "content": "fine"}
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
