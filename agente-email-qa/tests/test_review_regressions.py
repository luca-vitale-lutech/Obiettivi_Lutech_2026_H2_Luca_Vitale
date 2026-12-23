"""Regressioni emerse dalla revisione del codice."""
import time

from conftest import GOLDEN, EXAMPLES
from email_qa.analyzer import analyze
from email_qa.css import parse_css
from email_qa.emulate import emulate
from email_qa.kb import load_kb
from email_qa.pipeline import QASession
from email_qa.preview import split_subscriber_spec

BASE = (GOLDEN / "01_pulita.html").read_text(encoding="utf-8")


def rules_of(html, clients=None):
    return {f.rule: f for f in analyze(html, clients)}


def test_personalization_strings_after_equals_are_not_unclosed_ampscript():
    html = BASE.replace('href="https://www.example-aurora.com/collezione"',
                        'href="https://x.com/?id=%%_subscriberkey%%&utm=%%=v(@u)=%%&k=%%sk%%"')
    html = html.replace("</body>", "%%[ SET @u = \"https://x?a=%%sk%%\" ]%%</body>")
    assert not [r for r in rules_of(html) if r.startswith("MC-AMP")]


def test_unclosed_inline_is_found_even_when_a_later_expression_is_valid():
    found = rules_of('<p>%%=Concat("a","b")</p><p>%%=v(@x)=%%</p>%%[ SET @x = 1 ]%%')
    assert found["MC-AMP-INLINE"].count == 1
    assert "MC-AMP-BLOCCO" in rules_of("<p>%%[ SET @a = 1 </p><p>%%[ SET @b = 2 ]%%</p>")


def test_several_set_statements_on_one_line_are_all_assigned():
    assert "MC-AMP-VAR" not in rules_of("%%[ SET @a = 1 SET @b = 2 ]%% %%=v(@a)=%% %%=v(@b)=%%")
    assert "MC-AMP-VAR" in rules_of("%%[ SET @a = 1 ]%% %%=v(@zz)=%%")


def test_malformed_at_rule_does_not_crash_the_analysis():
    assert parse_css("@ media (max-width:600px){a{color:red}} @{} b{color:blue}")
    assert analyze("<html><head><style>@ media (x){a{color:red}}</style></head><body>x</body></html>")


def test_sender_address_heuristic_is_not_fooled_by_common_words():
    shipping = BASE.replace("%%Member_Busname%% %%Member_Addr%%, %%Member_City%%", "Spedizione gratuita via corriere in 24 ore")
    assert "MC-ADDRESS" in rules_of(shipping)
    real = BASE.replace("%%Member_Busname%% %%Member_Addr%%, %%Member_City%%", "Aurora Outdoor, Via Garibaldi 5, Milano")
    assert "MC-ADDRESS" not in rules_of(real)


def test_doctype_check_is_linear_with_many_leading_comments():
    html = "<!-- a -->" * 40 + "<html><body>x</body></html>"
    t0 = time.perf_counter()
    assert "Q-DOCTYPE" in rules_of(html)
    assert time.perf_counter() - t0 < 1


def test_windows_paths_with_contact_key():
    assert split_subscriber_spec(r"C:\dati\contatti.csv:C002") == (r"C:\dati\contatti.csv", "C002")
    assert split_subscriber_spec("C:/dati/contatti.csv") == ("C:/dati/contatti.csv", "")
    assert split_subscriber_spec("../x/contatti.csv:C001") == ("../x/contatti.csv", "C001")


def test_emulation_removes_scripts_handlers_and_redirects():
    html = ('<html><head><meta http-equiv="refresh" content="0;url=http://evil"></head><body>'
            '<script>alert(1)</script><img src="a.png" onerror="fetch(1)"><iframe src="http://x"></iframe></body></html>')
    out = emulate(html, "apple_mail", load_kb())
    assert "<script" not in out and "onerror" not in out and "iframe" not in out and "refresh" not in out.lower()


def make(small=None):
    from email_qa.config import DEFAULTS
    import copy
    cfg = copy.deepcopy(DEFAULTS)
    cfg["clients"] = ["outlook_desktop", "apple_mail"]
    return QASession(cfg, "t", small or (EXAMPLES / "aurora_newsletter_primavera.html").read_text(encoding="utf-8"))


def test_fix_cannot_touch_ampscript():
    s = make()
    res = s.apply_patches([{"find": "%%[ ENDIF ]%%", "replace": ""}])
    assert res["accepted"] is False and "AMPscript" in res["rejected"][0]["motivo"]


def test_fix_that_only_deletes_the_styles_is_not_an_improvement():
    s = make()
    html = s.html
    style = html[html.index("<style"):html.index("</style>") + len("</style>")]
    res = s.apply_patches([{"find": style, "replace": ""}])
    assert res["accepted"] is False and s.fixed_html == ""


def test_fix_that_deletes_content_is_rejected_even_if_problems_drop():
    base = BASE.replace('style="color:#1f3a4d;">Vai', 'style="color:#1f3a4d;border-radius:8px;">Vai')
    s = make(base)
    link = '<a href="https://www.example-aurora.com/collezione" style="color:#1f3a4d;border-radius:8px;">Vai alla collezione</a>'
    res = s.apply_patches([{"find": link, "replace": ""}])
    assert res["accepted"] is False and "elimina" in res["reason"]
    ok = s.apply_patches([{"find": "border-radius:8px;", "replace": ""}])
    assert ok["accepted"] is True
