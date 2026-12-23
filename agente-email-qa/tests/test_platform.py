import csv
import os

import pytest

from conftest import GOLDEN, EXAMPLES, StubResponse
from email_qa import cli
from email_qa.config import load_config
from email_qa.links import check_urls, extract_urls, link_findings
from email_qa.metrics import PhaseTimer, compare, format_comparison, log_run
from email_qa.preview import load_subscriber, prepare_preview

CONTATTI = EXAMPLES.parent.parent / "materiali-esercizi" / "contatti_esercizio.csv"


def test_config_merges_file_and_expands_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("MC_SECRET_TEST", "s3gr3to")
    f = tmp_path / "c.yaml"
    f.write_text("clients: [gmail]\nllm:\n  model: llama3.1\nmarketing_cloud:\n  client_secret: ${MC_SECRET_TEST}\n  client_id: ${NON_ESISTE}\n", encoding="utf-8")
    cfg = load_config(str(f))
    assert cfg["clients"] == ["gmail"] and cfg["llm"]["model"] == "llama3.1" and cfg["llm"]["max_steps"] == 14
    assert cfg["marketing_cloud"]["client_secret"] == "s3gr3to" and cfg["marketing_cloud"]["client_id"] == ""
    with pytest.raises(FileNotFoundError):
        load_config(str(tmp_path / "manca.yaml"))


def test_preview_fills_personalization_and_drops_ampscript():
    sub = load_subscriber(f"{CONTATTI}:C002")
    assert sub["FirstName"] == "Marco" and sub["Tier"] == "Silver"
    out = prepare_preview('%%[ SET @a = 1 ]%%<p>Ciao %%FirstName%% %%=v(@a)=%%</p><a href="%%unsub_center_url%%">x</a>%%Sconosciuta%%', sub)
    assert out == '<p>Ciao Marco [valore]</p><a href="#">x</a>[Sconosciuta]'
    assert load_subscriber("") == {} and load_subscriber(f"{CONTATTI}:C999") == {}


def test_link_checker_with_stub_session(stub_session):
    html = ('<a href="https://ok.it/a?x=1&amp;y=2">a</a><a href="https://rotto.it/b">b</a><a href="mailto:x@y.it">m</a>'
            '<a href="%%view_email_url%%">v</a><img src="https://ok.it/i.png"><a href="https://ok.it/a?x=1&amp;y=2">dup</a>')
    urls = extract_urls(html)
    assert urls == ["https://ok.it/a?x=1&y=2", "https://rotto.it/b", "https://ok.it/i.png"]

    class S:
        def head(self, u, **kw):
            return StubResponse(404 if "rotto" in u else 200)

        def get(self, u, **kw):
            return StubResponse(404 if "rotto" in u else 200)

    findings = link_findings(check_urls(urls, session=S()))
    assert [f.rule for f in findings] == ["L-BROKEN"] and "rotto.it" in findings[0].detail


def test_metrics_log_and_comparison(tmp_path):
    timer = PhaseTimer()
    with timer.phase("analisi"):
        pass
    log_run(tmp_path, "mail", "deterministico", False, timer, {"alta": 1, "media": 2, "bassa": 3})
    with (tmp_path / "baseline_manuale.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["data", "operatore", "email", "minuti", "note"])
        w.writerow(["2026-01-10", "LV", "newsletter", "30", ""])
        w.writerow(["2026-01-11", "LV", "newsletter", "10", ""])
    res = compare(tmp_path, overhead_minutes=2.0)
    assert res["n_runs"] == 1 and res["n_baseline"] == 2 and res["manuale_min"] == 20
    assert 1.99 < res["automatico_attivo_min"] < 2.1
    assert round(res["riduzione_attiva_pct"]) == 90 and res["obiettivo_30"] and res["obiettivo_50"]
    assert "RAGGIUNTO" in format_comparison(res)
    assert compare(tmp_path, 2.0, baseline_override=2.2)["obiettivo_30"] is False


def test_comparison_without_baseline_says_so(tmp_path):
    text = format_comparison(compare(tmp_path))
    assert "n.d." in text


def test_cli_check_and_fail_on(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "out"
    code = cli.main(["check", str(EXAMPLES / "aurora_newsletter_moderna.html"), "--no-render", "--out", str(out), "--fail-on", "alta"])
    assert code == 1 and (out / "report.html").exists() and (out / "report.json").exists()
    text = capsys.readouterr().out
    assert "Outlook desktop" in text and "KO" in text
    assert (tmp_path / "metrics" / "runs.csv").exists()
    code = cli.main(["check", str(GOLDEN / "01_pulita.html"), "--no-render", "--out", str(tmp_path / "o2"), "--fail-on", "bassa"])
    assert code == 0


def test_markdown_report_shows_cited_tags_as_text(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = str(EXAMPLES / "aurora_newsletter_moderna.html")
    assert cli.main(["check", src, "--no-render", "--out", str(tmp_path / "o")]) == 0
    md = (tmp_path / "o" / "report.md").read_text(encoding="utf-8")
    assert 'tabelle annidate (\\<table role="presentation">) con \\<td> affiancati' in md
    assert "Foglio di stile esterno (\\<link>)" in md
    assert "`<body>`" in md and "<table" not in md.replace("\\<table", "")


def test_cli_errors_and_bench(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["check", "manca.html"]) == 2
    assert cli.main(["bench"]) == 0
    assert "accuratezza 100%" in capsys.readouterr().out


def test_agent_without_model_can_fail_or_fall_back(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "c.yaml").write_text("llm:\n  base_url: http://127.0.0.1:9/v1\nstub_images: true\nclients: [apple_mail]\n", encoding="utf-8")
    src = str(GOLDEN / "01_pulita.html")
    assert cli.main(["--config", "c.yaml", "agent", src, "--no-fallback"]) == 2
    assert cli.main(["--config", "c.yaml", "agent", src, "--out", str(tmp_path / "o")]) == 0
    captured = capsys.readouterr()
    assert "modalita' deterministica" in captured.err and "deterministico (AI non disponibile)" in captured.out


def test_agent_that_does_not_finish_is_not_labelled_as_ai(tmp_path, capsys, monkeypatch):
    from email_qa.llm import LLMError

    class BrokenLLM:
        model = "modello-rotto"

        def __init__(self, *_args, **_kwargs):
            pass

        def available(self):
            return True

        def chat(self, *_args, **_kwargs):
            raise LLMError("Formato di risposta del modello inatteso.")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "LLMClient", BrokenLLM)
    (tmp_path / "c.yaml").write_text("stub_images: true\nclients: [apple_mail]\n", encoding="utf-8")
    src = str(GOLDEN / "01_pulita.html")
    assert cli.main(["--config", "c.yaml", "agent", src, "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "modalita': deterministico (agente AI qwen2.5:7b non completato)" in out
    report_md = (tmp_path / "o" / "report.md").read_text(encoding="utf-8")
    assert "## Note" in report_md and "Formato di risposta del modello inatteso" in report_md
    assert cli.main(["--config", "c.yaml", "agent", src, "--no-fallback", "--out", str(tmp_path / "o2")]) == 2
    assert (tmp_path / "o2" / "report.html").exists()
