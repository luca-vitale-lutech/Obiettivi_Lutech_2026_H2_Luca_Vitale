import json
from pathlib import Path

import pytest

from conftest import GOLDEN, ScriptedLLM, StubResponse, tool_call
from email_qa.agent import EmailQAAgent
from email_qa.llm import LLMClient, LLMError
from email_qa.pipeline import QASession

BASE = (GOLDEN / "01_pulita.html").read_text(encoding="utf-8")
WITH_RADIUS = BASE.replace('style="color:#1f3a4d;">Vai', 'style="color:#1f3a4d;border-radius:8px;">Vai')


@pytest.fixture
def small_cfg(cfg):
    cfg["clients"] = ["outlook_desktop", "apple_mail"]
    return cfg


def make_session(small_cfg, html=WITH_RADIUS):
    return QASession(small_cfg, "email-test", html, "test.html")


def test_agent_happy_path_fix_is_verified_and_invalid_ids_dropped(small_cfg):
    s = make_session(small_cfg)
    llm = ScriptedLLM([
        tool_call("analyze_email", {}, "1"),
        tool_call("render_previews", {}, "2"),
        tool_call("search_source", {"query": "border-radius"}, "3"),
        tool_call("apply_fixes", {"patches": [{"find": "border-radius:8px;", "replace": "", "reason": "non supportato"}]}, "4"),
        tool_call("write_report", {"summary": "Un solo problema, risolto.",
                                   "comments": {"css-border-radius": "Rimosso.", "css-inventato": "???"}}, "5"),
    ])
    info = EmailQAAgent(s, llm).run()
    paths = s.finalize(mode="agente AI (test)")
    assert info["completed_by_ai"] and info["tools"][-1] == "write_report"
    assert [f.rule for f in s.base_findings] == ["css-border-radius"]
    assert s.findings == [] and "border-radius" not in s.fixed_html
    assert s.ai["comments"] == {"css-border-radius": "Rimosso."} and s.ai["invalid_ids"] == ["css-inventato"]
    assert s.screens and s.screens_fixed
    diff = Path(paths["html"]).parent.joinpath("fix.diff").read_text(encoding="utf-8")
    assert Path(paths["fixed_html"]).exists() and diff.startswith("--- originale.html") and "border-radius:8px" in diff
    data = json.loads(Path(paths["json"]).read_text(encoding="utf-8"))
    assert data["summary_after_fix"] == {"alta": 0, "media": 0, "bassa": 0} and data["remaining_after_fix"] == []
    html = Path(paths["html"]).read_text(encoding="utf-8")
    assert "risolto" in html and "Commento dell'agente AI" in html and "Email corretta" in html


def test_bad_fix_is_rejected_by_the_rule_engine(small_cfg):
    s = make_session(small_cfg)
    s.analyze()
    res = s.apply_patches([{"find": "border-radius:8px;", "replace": "border-radius:8px;display:flex;"}])
    assert res["accepted"] is False and "css-display-flex" in res["new_findings"]
    assert s.fixed_html == "" and "display:flex" not in s.html


def test_ambiguous_or_missing_patch_text_is_refused(small_cfg):
    s = make_session(small_cfg)
    res = s.apply_patches([{"find": "padding", "replace": "x"}, {"find": "non-esiste", "replace": "y"}])
    assert res["accepted"] is False and res["applied"] == 0 and len(res["rejected"]) == 2
    assert s.html == WITH_RADIUS


def test_report_is_completed_even_if_model_never_calls_write_report(small_cfg):
    s = make_session(small_cfg)
    llm = ScriptedLLM([{"role": "assistant", "content": "Ho finito."}, {"role": "assistant", "content": "Tutto ok."}])
    info = EmailQAAgent(s, llm).run()
    paths = s.finalize(mode="agente AI (test)")
    assert not info["completed_by_ai"] and s.ai["summary"] == "Tutto ok."
    assert s.analyzed and s.rendered and Path(paths["html"]).exists()
    assert any("non ha completato" in n for n in s.notes)


def test_llm_failure_falls_back_to_deterministic_results(small_cfg):
    s = make_session(small_cfg)
    info = EmailQAAgent(s, ScriptedLLM([LLMError("giu'")]), max_steps=3).run()
    assert info["error"] == "giu'" and s.analyzed and s.rendered
    assert [f.rule for f in s.findings] == ["css-border-radius"]


def test_unknown_tool_and_bad_arguments_return_errors_not_crashes(small_cfg):
    s = make_session(small_cfg)
    agent = EmailQAAgent(s, ScriptedLLM([]))
    assert "sconosciuto" in agent._dispatch("fai_caffe", {})["errore"]
    assert "ValueError" in agent._dispatch("read_source", {"offset": "abc"})["errore"]
    assert "non abilitata" in agent._dispatch("review_previews", {})["errore"]
    assert "nessuna correzione" in agent._dispatch("render_previews", {"fixed": True})["errore"]


def test_vision_review_sends_screenshots_to_the_model(small_cfg):
    s = make_session(small_cfg)
    s.render()
    llm = ScriptedLLM([{"role": "assistant", "content": "Outlook: pulsante invisibile."}])
    out = EmailQAAgent(s, llm, vision=True)._dispatch("review_previews", {})
    parts = llm.seen[0][0]["content"]
    assert [p["type"] for p in parts].count("image_url") == 2
    assert parts[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert out["osservazioni_non_verificate"] == "Outlook: pulsante invisibile." and s.ai["visual_notes"]


def test_llm_client_builds_openai_request_and_handles_errors(stub_session):
    stub_session.add("POST", "/chat/completions", StubResponse(200, {"choices": [{"message": {"role": "assistant", "content": "ciao"}}]}))
    client = LLMClient("http://localhost:11434/v1/", "m", "k", session=stub_session)
    msg = client.chat([{"role": "user", "content": "x"}], tools=[{"type": "function"}])
    body = stub_session.calls[0]["json"]
    assert msg["content"] == "ciao" and body["model"] == "m" and body["tool_choice"] == "auto"
    assert stub_session.calls[0]["url"] == "http://localhost:11434/v1/chat/completions"
    assert stub_session.calls[0]["headers"]["Authorization"] == "Bearer k"
    stub_session.routes.clear()
    stub_session.add("POST", "/chat/completions", StubResponse(500))
    with pytest.raises(LLMError):
        client.chat([])


def test_llm_client_retries_without_temperature_and_explains_errors(stub_session):
    rejected = StubResponse(400, {"error": {"message": "Unsupported value: 'temperature' does not support 0.0 with this model."}})
    ok = StubResponse(200, {"choices": [{"message": {"role": "assistant", "content": "ok"}}]})
    stub_session.add("POST", "/chat/completions", rejected, ok, ok)
    client = LLMClient("https://risorsa.openai.azure.com/openai/v1", "gpt-5-mini", "chiave-segreta", session=stub_session)
    assert client.chat([{"role": "user", "content": "x"}])["content"] == "ok"
    assert client.chat([{"role": "user", "content": "y"}])["content"] == "ok"
    sent = [c["json"] for c in stub_session.calls]
    assert "temperature" in sent[0] and "temperature" not in sent[1] and "temperature" not in sent[2]
    stub_session.routes.clear()
    stub_session.add("POST", "/chat/completions",
                     StubResponse(401, {"error": {"code": "401", "message": "Access denied: chiave-segreta is invalid"}}))
    with pytest.raises(LLMError, match=r"HTTP 401\): Access denied: \[REDACTED\] is invalid"):
        client.chat([])
