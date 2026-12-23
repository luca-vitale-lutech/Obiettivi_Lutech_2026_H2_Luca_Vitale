import pytest
from bs4 import BeautifulSoup

from conftest import GOLDEN, TEMPLATE
from email_qa.analyzer import ALL_CLIENTS, analyze, client_verdicts, summarize
from email_qa.bench import run_bench
from email_qa.emulate import emulate
from email_qa.kb import load_kb
from email_qa.rules import severity_for


def rules_of(html, clients=None):
    return {f.rule: f for f in analyze(html, clients)}


def test_golden_set_is_100_percent():
    res = run_bench(GOLDEN)
    assert res["casi"] == 10
    assert res["accuratezza_pct"] == 100 and res["precisione_pct"] == 100 and res["richiamo_pct"] == 100


def test_bench_detects_a_wrong_expectation(tmp_path):
    (tmp_path / "x.html").write_text((GOLDEN / "01_pulita.html").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "x.expected.json").write_text('{"regole_attese": ["css-position"]}', encoding="utf-8")
    res = run_bench(tmp_path)
    assert res["casi_corretti"] == 0 and res["dettaglio"][0]["mancanti"] == ["css-position"]


@pytest.mark.parametrize("level,impact_slug,expected", [
    ("n", "css-display-flex", "alta"), ("a", "css-display-flex", "media"),
    ("n", "css-border-radius", "media"), ("a", "css-border-radius", "bassa"),
    ("n", "css-transition", "bassa"), ("a", "css-transition", None),
    ("a", "css-max-width", None), ("y", "css-position", None),
])
def test_severity_matrix(level, impact_slug, expected):
    assert severity_for(impact_slug, level) == expected


def test_real_template_has_only_the_empty_title():
    findings = analyze(TEMPLATE.read_text(encoding="utf-8"))
    assert [f.rule for f in findings] == ["Q-TITLE"]
    assert set(client_verdicts(findings, ALL_CLIENTS).values()) == {"OK"}


def test_modern_css_breaks_outlook_desktop_but_not_apple_mail():
    html = (GOLDEN / "03_css_moderno.html").read_text(encoding="utf-8")
    verdicts = client_verdicts(analyze(html), ALL_CLIENTS)
    assert verdicts["outlook_desktop"] == "KO" and verdicts["apple_mail"] != "KO"
    # su Apple Mail resta solo il supporto parziale di position
    assert [f.rule for f in analyze(html, ["apple_mail"])] == ["css-position"]


def test_client_filter_limits_findings():
    html = '<div style="display:flex">x</div>'
    found = rules_of(html, ["outlook_desktop"])
    assert set(found["css-display-flex"].client_severity) == {"outlook_desktop"}
    assert "css-display-flex" not in rules_of(html, ["apple_mail"])


def test_ids_are_stable_rule_names():
    for f in analyze((GOLDEN / "03_css_moderno.html").read_text(encoding="utf-8")):
        assert f.id == f.rule


def test_gmail_clip_thresholds():
    base = (GOLDEN / "01_pulita.html").read_text(encoding="utf-8")
    big = base.replace("</body>", "<!--" + "x" * 105000 + "--></body>")
    assert rules_of(big)["Q-GMAIL-CLIP"].severity == "alta"
    near = base.replace("</body>", "<!--" + "x" * 85000 + "--></body>")
    assert rules_of(near)["Q-GMAIL-CLIP"].severity == "media"
    assert "Q-GMAIL-CLIP" not in rules_of(base)


def test_ampscript_endif_missing_matches_the_course_exercise():
    html = (GOLDEN.parent / "aurora_newsletter_primavera.html").read_text(encoding="utf-8")
    assert "MC-AMP-IF" not in rules_of(html)
    broken = html.replace('%%[ ENDIF ]%%', '')
    found = rules_of(broken)
    assert found["MC-AMP-IF"].severity == "alta" and "2 IF e 1 ENDIF" in found["MC-AMP-IF"].detail


def test_ampscript_text_in_strings_is_not_counted():
    html = '<p>%%[ SET @a = "IF this ENDIF is text" ]%%%%=v(@a)=%%</p>'
    assert not [r for r in rules_of(html) if r.startswith("MC-AMP")]


def test_unsubscribe_detected_by_text_or_url():
    assert "MC-UNSUB" not in rules_of('<a href="https://x.it/disiscrivi?unsub=1">x</a>')
    assert "MC-UNSUB" not in rules_of('<a href="https://x.it/p">Annulla l\'iscrizione</a>')
    assert "MC-UNSUB" in rules_of('<a href="https://x.it/p">Acquista</a>')


def test_emulation_removes_only_what_the_client_does_not_support():
    kb = load_kb()
    html = ('<html><head><style>.a{border-radius:4px;color:red}@media (max-width:600px){.a{display:block}}</style></head>'
            '<body><td style="background:url(x.jpg) #123456;display:flex;color:#fff">t</td></body></html>')
    outlook = emulate(html, "outlook_desktop", kb)
    assert "border-radius" not in outlook and "color:red" in outlook and "@media" not in outlook
    td = BeautifulSoup(outlook, "html.parser").find("td")["style"]
    assert "url(" not in td and "#123456" in td and "display:flex" not in td and "color:#fff" in td
    apple = emulate(html, "apple_mail", kb)
    assert "border-radius" in apple and "@media" in apple and "display:flex" in apple


def test_emulation_truncates_gmail_over_102kb():
    kb = load_kb()
    html = "<html><body><p>inizio</p><!--" + "x" * 110000 + "--><p>fine</p></body></html>"
    out = emulate(html, "gmail", kb)
    assert "Messaggio troncato" in out and "fine" not in out
    assert "fine" in emulate(html, "apple_mail", kb)


def test_summary_counts():
    counts = summarize(analyze((GOLDEN / "03_css_moderno.html").read_text(encoding="utf-8")))
    assert counts["alta"] >= 3 and counts["media"] >= 3
