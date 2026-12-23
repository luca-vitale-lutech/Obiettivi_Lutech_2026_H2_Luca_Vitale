"""Client minimale per le API REST di Salesforce Marketing Cloud.

Funzioni: lettura di un'email da Content Builder (asset) e invio di test tramite
Transactional Messaging API. Richiede un Installed Package "API Integration" (server-to-server)
con scope: Read su Content Builder (Saved Content) e, per l'invio, Email Send.
"""
from __future__ import annotations

import re
import uuid

import requests


class MarketingCloudError(RuntimeError):
    pass


def assemble_html(asset: dict) -> str:
    """Ricostruisce l'HTML completo di un asset email (anche basato su template con slot e blocchi)."""
    view = (asset.get("views") or {}).get("html") or {}
    content = view.get("content") or asset.get("content") or ""
    for key, slot in (view.get("slots") or {}).items():
        slot_html = slot.get("content", "") or ""
        for bkey, block in (slot.get("blocks") or {}).items():
            pattern = re.compile(r'<div[^>]*data-type="block"[^>]*data-key="%s"[^>]*>\s*</div>' % re.escape(bkey), re.I)
            slot_html = pattern.sub(lambda _m, b=block: b.get("content", ""), slot_html)
        slot_pat = re.compile(r'(<div[^>]*data-type="slot"[^>]*data-key="%s"[^>]*>)(.*?)(</div>)' % re.escape(key), re.I | re.S)
        content = slot_pat.sub(lambda m, s=slot_html: m.group(1) + s + m.group(3), content, count=1)
    return content


class MarketingCloud:
    def __init__(self, subdomain: str, client_id: str, client_secret: str, account_id: str = "",
                 session: requests.Session | None = None, timeout: float = 30):
        if not (subdomain and client_id and client_secret):
            raise MarketingCloudError("Configurazione Marketing Cloud incompleta (subdomain, client_id, client_secret).")
        self.auth_url = f"https://{subdomain}.auth.marketingcloudapis.com/v2/token"
        self.rest_url = f"https://{subdomain}.rest.marketingcloudapis.com"
        self.client_id, self.client_secret, self.account_id = client_id, client_secret, account_id
        self.session, self.timeout = session or requests.Session(), timeout
        self._token = ""

    def _authenticate(self):
        body = {"grant_type": "client_credentials", "client_id": self.client_id, "client_secret": self.client_secret}
        if self.account_id:
            body["account_id"] = self.account_id
        r = self.session.post(self.auth_url, json=body, timeout=self.timeout)
        if r.status_code != 200:
            raise MarketingCloudError(f"Autenticazione Marketing Cloud fallita (HTTP {r.status_code}).")
        self._token = r.json()["access_token"]

    def _request(self, method: str, path: str, **kwargs):
        if not self._token:
            self._authenticate()
        for attempt in (1, 2):
            r = self.session.request(method, self.rest_url + path, timeout=self.timeout,
                                     headers={"Authorization": f"Bearer {self._token}"}, **kwargs)
            if r.status_code == 401 and attempt == 1:
                self._authenticate()
                continue
            return r
        return r

    def get_asset(self, asset_id) -> dict:
        r = self._request("GET", f"/asset/v1/content/assets/{asset_id}")
        if r.status_code != 200:
            raise MarketingCloudError(f"Asset {asset_id} non leggibile (HTTP {r.status_code}).")
        return r.json()

    def find_asset(self, name: str) -> dict:
        body = {"page": {"page": 1, "pageSize": 5},
                "query": {"property": "name", "simpleOperator": "equals", "value": name}}
        r = self._request("POST", "/asset/v1/content/assets/query", json=body)
        if r.status_code != 200:
            raise MarketingCloudError(f"Ricerca asset '{name}' fallita (HTTP {r.status_code}).")
        items = r.json().get("items") or []
        if not items:
            raise MarketingCloudError(f"Nessun asset chiamato '{name}'.")
        return self.get_asset(items[0]["id"])

    def fetch_email(self, ref: str):
        """ref = 'mc:12345' (ID asset) oppure 'mc:name:Nome asset'. Ritorna (nome, html)."""
        ref = ref[3:] if ref.startswith("mc:") else ref
        asset = self.find_asset(ref[5:]) if ref.startswith("name:") else self.get_asset(ref)
        return asset.get("name", f"asset-{asset.get('id', '')}"), assemble_html(asset)

    def send_test(self, definition_key: str, to: str, contact_key: str = "", attributes: dict | None = None) -> str:
        """Invia l'email della definizione transazionale `definition_key` a un destinatario di test."""
        message_key = f"qa-{uuid.uuid4().hex[:12]}"
        body = {"definitionKey": definition_key,
                "recipient": {"contactKey": contact_key or to, "to": to, "attributes": attributes or {}}}
        r = self._request("POST", f"/messaging/v1/email/messages/{message_key}", json=body)
        if r.status_code not in (200, 202):
            raise MarketingCloudError(f"Invio di test a {to} rifiutato (HTTP {r.status_code}).")
        return message_key
