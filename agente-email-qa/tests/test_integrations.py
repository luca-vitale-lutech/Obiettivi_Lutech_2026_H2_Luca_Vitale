from datetime import datetime, timezone

import pytest

from conftest import StubResponse
from email_qa.graph import Graph, GraphError
from email_qa import graph as graph_module
from email_qa.mc import MarketingCloud, MarketingCloudError, assemble_html
from email_qa.models import SeedResult
from email_qa.pipeline import QASession
from email_qa.seed import check_imap, parse_auth, seed_findings, wait_for_delivery

SINCE = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)


# ---- Marketing Cloud ---------------------------------------------------------------------
def make_mc(stub):
    stub.add("POST", "auth.marketingcloudapis.com/v2/token", StubResponse(200, {"access_token": "T1"}))
    return MarketingCloud("abc123", "id", "secret", "999", session=stub)


def test_mc_requires_configuration():
    with pytest.raises(MarketingCloudError):
        MarketingCloud("", "", "")


def test_mc_reads_asset_with_bearer_token(stub_session):
    mc = make_mc(stub_session)
    stub_session.add("GET", "/asset/v1/content/assets/42", StubResponse(200, {"id": 42, "name": "Newsletter", "views": {"html": {"content": "<p>x</p>"}}}))
    name, html = mc.fetch_email("mc:42")
    assert (name, html) == ("Newsletter", "<p>x</p>")
    auth = stub_session.calls[0]
    assert auth["url"] == "https://abc123.auth.marketingcloudapis.com/v2/token"
    assert auth["json"] == {"grant_type": "client_credentials", "client_id": "id", "client_secret": "secret", "account_id": "999"}
    assert stub_session.calls[1]["headers"]["Authorization"] == "Bearer T1"
    assert stub_session.calls[1]["url"].startswith("https://abc123.rest.marketingcloudapis.com/")


def test_mc_refreshes_expired_token(stub_session):
    mc = make_mc(stub_session)
    stub_session.routes[0][2] = [StubResponse(200, {"access_token": "T1"}), StubResponse(200, {"access_token": "T2"})]
    stub_session.add("GET", "/assets/7", StubResponse(401), StubResponse(200, {"id": 7, "content": "<b>ok</b>"}))
    assert mc.get_asset(7)["content"] == "<b>ok</b>"
    assert stub_session.calls[-1]["headers"]["Authorization"] == "Bearer T2"


def test_mc_finds_asset_by_name(stub_session):
    mc = make_mc(stub_session)
    stub_session.add("POST", "/assets/query", StubResponse(200, {"items": [{"id": 5}]}))
    stub_session.add("GET", "/assets/5", StubResponse(200, {"id": 5, "name": "Primavera", "content": "<i>a</i>"}))
    assert mc.fetch_email("mc:name:Primavera")[0] == "Primavera"
    assert stub_session.calls[1]["json"]["query"]["value"] == "Primavera"


def test_mc_asset_errors_are_explicit(stub_session):
    mc = make_mc(stub_session)
    stub_session.add("GET", "/assets/9", StubResponse(404))
    with pytest.raises(MarketingCloudError, match="404"):
        mc.get_asset(9)


def test_assemble_template_based_email_with_slot_and_block():
    asset = {"views": {"html": {
        "content": '<body><div data-type="slot" data-key="contenuto"></div></body>',
        "slots": {"contenuto": {"content": '<div data-type="block" data-key="b1"></div>',
                                "blocks": {"b1": {"content": "<p>Ciao</p>"}}}}}}}
    assert assemble_html(asset) == '<body><div data-type="slot" data-key="contenuto"><p>Ciao</p></div></body>'


def test_mc_send_test_uses_transactional_api(stub_session):
    mc = make_mc(stub_session)
    stub_session.add("POST", "/messaging/v1/email/messages/", StubResponse(202, {"requestId": "r"}))
    key = mc.send_test("qa-def", "seed@example.com", "S1", {"QARun": "x"})
    call = stub_session.calls[-1]
    assert key.startswith("qa-") and call["url"].endswith(key)
    assert call["json"] == {"definitionKey": "qa-def", "recipient": {"contactKey": "S1", "to": "seed@example.com", "attributes": {"QARun": "x"}}}
    stub_session.routes[-1][2] = [StubResponse(400)]
    with pytest.raises(MarketingCloudError):
        mc.send_test("qa-def", "seed@example.com")


# ---- Microsoft Graph / SharePoint --------------------------------------------------------
def make_graph(stub):
    stub.add("POST", "login.microsoftonline.com/TEN/oauth2/v2.0/token", StubResponse(200, {"access_token": "G1"}))
    return Graph("TEN", "cid", "sec", session=stub)


def test_graph_token_and_small_upload(stub_session):
    g = make_graph(stub_session)
    stub_session.add("GET", "/sites/contoso.sharepoint.com:/sites/Team", StubResponse(200, {"id": "SITE"}))
    stub_session.add("PUT", "/sites/SITE/drive/root:/Report%20QA/a.html:/content", StubResponse(201, {"webUrl": "https://sp/a.html"}))
    site = g.site_id("contoso.sharepoint.com", "sites/Team")
    assert g.upload_file(site, "Report QA", "a.html", b"<html>", "text/html") == "https://sp/a.html"
    token_call = stub_session.calls[0]
    assert token_call["data"]["scope"] == "https://graph.microsoft.com/.default" and token_call["data"]["grant_type"] == "client_credentials"
    assert stub_session.calls[-1]["headers"]["Content-Type"] == "text/html"


def test_graph_large_upload_uses_session_in_chunks(stub_session, monkeypatch):
    monkeypatch.setattr(graph_module, "SIMPLE_UPLOAD_LIMIT", 10)
    monkeypatch.setattr(graph_module, "CHUNK", 8)
    g = make_graph(stub_session)
    stub_session.add("POST", "createUploadSession", StubResponse(200, {"uploadUrl": "https://upload/u1"}))
    stub_session.add("PUT", "https://upload/u1", StubResponse(202), StubResponse(201, {"webUrl": "https://sp/big.html"}))
    assert g.upload_file("SITE", "R", "big.html", b"x" * 20) == "https://sp/big.html"
    ranges = [c["headers"]["Content-Range"] for c in stub_session.calls if c["url"] == "https://upload/u1"]
    assert ranges == ["bytes 0-7/20", "bytes 8-15/20", "bytes 16-19/20"]


def test_graph_errors(stub_session):
    g = make_graph(stub_session)
    stub_session.add("GET", "/sites/", StubResponse(404))
    with pytest.raises(GraphError, match="404"):
        g.site_id("h", "/sites/x")
    with pytest.raises(GraphError):
        Graph("", "", "")


def test_report_upload_from_session(cfg, stub_session, tmp_path):
    cfg["microsoft365"]["sharepoint"].update({"hostname": "contoso.sharepoint.com", "site_path": "/sites/Marketing"})
    s = QASession(cfg, "mail", "<html></html>", outdir=tmp_path / "o")
    s.report_paths = {"html": str(tmp_path / "r.html")}
    (tmp_path / "r.html").write_text("<html>report</html>", encoding="utf-8")
    g = make_graph(stub_session)
    stub_session.add("GET", "/sites/contoso.sharepoint.com", StubResponse(200, {"id": "S"}))
    stub_session.add("PUT", "/content", StubResponse(200, {"webUrl": "https://sp/r"}))
    assert s.upload_report(graph=g) == "https://sp/r"
    assert stub_session.calls[-1]["data"] == b"<html>report</html>"


# ---- Caselle seed ------------------------------------------------------------------------
class FakeGraph:
    def __init__(self, by_folder):
        self.by_folder, self.calls = by_folder, []

    def list_messages(self, user, folder, since_iso, top=25):
        self.calls.append((user, folder, since_iso))
        return self.by_folder.get(folder, [])


def graph_msg(subject, auth="spf=pass; dkim=pass; dmarc=pass"):
    return {"subject": subject, "receivedDateTime": "2026-01-01T10:01:00Z", "body": {"content": "<p>ciao</p>"},
            "internetMessageHeaders": [{"name": "Authentication-Results", "value": f"mx.microsoft.com; {auth}"}]}


def test_parse_auth_results():
    assert parse_auth("mx.google.com; dkim=pass header.i=@x; spf=fail smtp.mailfrom=y; dmarc=pass (p=NONE)") == \
        {"spf": "fail", "dkim": "pass", "dmarc": "pass"}
    assert parse_auth("") == {"spf": "", "dkim": "", "dmarc": ""}


def test_graph_mailbox_inbox_and_spam_detection():
    box = {"name": "m365", "kind": "graph", "user": "seed@contoso.com", "provider": "Microsoft 365"}
    g = FakeGraph({"inbox": [graph_msg("Altro oggetto")], "junkemail": [graph_msg("Saldi Aurora", "spf=fail; dkim=pass; dmarc=fail")]})
    res = wait_for_delivery([box], SINCE, "saldi aurora", 0, 1, graph=g)[0]
    assert res.found and res.folder == "spam" and (res.spf, res.dkim, res.dmarc) == ("fail", "pass", "fail")
    assert g.calls[0][2] == "2026-01-01T10:00:00Z"
    rules = [f.id for f in seed_findings([res])]
    assert rules == ["S-SPAM:m365", "S-AUTH:m365"]


class FakeIMAP:
    mailbox = {"INBOX": [], "[Gmail]/Spam": []}
    logged_out = False

    def __init__(self, host, timeout=None):
        self.host, self.folder = host, None

    def login(self, user, password):
        assert (user, password) == ("seed@gmail.com", "app-pwd")

    def select(self, folder, readonly=True):
        name = folder.strip('"')
        self.folder = name
        return ("OK", [b"1"]) if name in self.mailbox else ("NO", [])

    def search(self, charset, *criteria):
        assert criteria[0] == "SINCE" and criteria[1] == "01-Jan-2026"
        return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.mailbox[self.folder])))]

    def fetch(self, mid, spec):
        raw = self.mailbox[self.folder][int(mid) - 1]
        return "OK", [(b"1 (RFC822.SIZE 4321 BODY[HEADER] {%d}" % len(raw), raw), b")"]

    def logout(self):
        FakeIMAP.logged_out = True


def header(subject, date="Thu, 01 Jan 2026 10:05:00 +0000"):
    return (f"Subject: {subject}\r\nDate: {date}\r\nAuthentication-Results: mx.google.com; spf=pass; dkim=pass; dmarc=pass\r\n\r\n").encode()


def test_imap_mailbox_finds_message_in_inbox_and_in_spam():
    box = {"name": "gmail", "provider": "Gmail", "host": "imap.gmail.com", "user": "seed@gmail.com", "password": "app-pwd",
           "provider_key": "gmail"}
    FakeIMAP.mailbox = {"INBOX": [header("Vecchia email", "Wed, 31 Dec 2025 10:00:00 +0000"), header("=?utf-8?q?Saldi_Aurora?=")], "[Gmail]/Spam": []}
    res = check_imap(box, SINCE, "saldi aurora", FakeIMAP)
    assert res.folder == "inbox" and res.size_bytes == 4321 and res.dmarc == "pass" and FakeIMAP.logged_out
    FakeIMAP.mailbox = {"INBOX": [], "[Gmail]/Spam": [header("Saldi Aurora")]}
    assert check_imap(box, SINCE, "saldi aurora", FakeIMAP).folder == "spam"
    FakeIMAP.mailbox = {"INBOX": [], "[Gmail]/Spam": []}
    assert check_imap(box, SINCE, "saldi aurora", FakeIMAP) is None


def test_wait_polls_until_message_arrives_and_times_out_otherwise():
    box = {"name": "m365", "kind": "graph", "user": "u"}
    arrivals = [[], [], [graph_msg("Saldi")]]

    class Later(FakeGraph):
        def list_messages(self, user, folder, since_iso, top=25):
            return arrivals.pop(0) if folder == "inbox" and arrivals else []

    clock = {"t": 0.0}
    sleeps = []
    res = wait_for_delivery([box], SINCE, "saldi", 100, 10, graph=Later({}), sleep=lambda s: (sleeps.append(s), clock.__setitem__("t", clock["t"] + s)),
                            monotonic=lambda: clock["t"])
    assert res[0].found and sleeps == [10, 10]
    res = wait_for_delivery([box], SINCE, "mai", 30, 10, graph=FakeGraph({}), sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                            monotonic=lambda: clock["t"])
    assert not res[0].found and "non ricevuto" in res[0].note
    assert [f.rule for f in seed_findings(res)] == ["S-NON-RICEVUTA"]


def test_one_failing_mailbox_does_not_stop_the_others():
    boxes = [{"name": "rotta", "kind": "imap", "host": "x", "user": "u", "password": "p"},
             {"name": "ok", "kind": "graph", "user": "u"}]
    res = wait_for_delivery(boxes, SINCE, "saldi", 0, 1, graph=FakeGraph({"inbox": [graph_msg("Saldi")]}),
                            imap_factory=lambda host, timeout=None: (_ for _ in ()).throw(OSError("rete")))
    assert [r.found for r in res] == [False, True] and "OSError" in res[0].note


def test_session_seed_test_end_to_end_with_doubles(cfg):
    cfg["seed"].update({"recipients": [{"email": "a@x.com", "contact_key": "K1"}], "subject_contains": "Saldi", "wait_seconds": 0,
                        "mailboxes": [{"name": "m365", "kind": "graph", "user": "u"}]})
    cfg["marketing_cloud"]["definition_key"] = "qa-def"

    class FakeMC:
        sent = []

        def send_test(self, definition, to, contact_key="", attributes=None):
            self.sent.append((definition, to, contact_key, attributes))

    s = QASession(cfg, "mail", "<html></html>")
    s.analyze()
    res = s.seed_test(mc=FakeMC(), graph=FakeGraph({"junkemail": [graph_msg("Saldi")]}))
    assert FakeMC.sent[0][:3] == ("qa-def", "a@x.com", "K1") and "QARun" in FakeMC.sent[0][3]
    assert res[0].folder == "spam" and s.seeded
    assert "S-SPAM:m365" in [f.id for f in s.findings]


def test_seed_not_configured_is_an_explicit_error(cfg):
    with pytest.raises(RuntimeError, match="non configurato"):
        QASession(cfg, "mail", "<html></html>").seed_test()
