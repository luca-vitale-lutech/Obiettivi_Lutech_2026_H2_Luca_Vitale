"""Client minimale Microsoft Graph (autenticazione app-only): SharePoint, posta."""
from __future__ import annotations

import urllib.parse

import requests

GRAPH = "https://graph.microsoft.com/v1.0"
SIMPLE_UPLOAD_LIMIT = 4 * 1024 * 1024
CHUNK = 327680 * 8   # multiplo di 320 KiB, richiesto da Graph


class GraphError(RuntimeError):
    pass


class Graph:
    def __init__(self, tenant_id: str, client_id: str, client_secret: str,
                 session: requests.Session | None = None, timeout: float = 60):
        if not (tenant_id and client_id and client_secret):
            raise GraphError("Configurazione Microsoft 365 incompleta (tenant_id, client_id, client_secret).")
        self.tenant_id, self.client_id, self.client_secret = tenant_id, client_id, client_secret
        self.session, self.timeout = session or requests.Session(), timeout
        self._token = ""

    def _authenticate(self):
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        r = self.session.post(url, data={"grant_type": "client_credentials", "client_id": self.client_id,
                                         "client_secret": self.client_secret,
                                         "scope": "https://graph.microsoft.com/.default"}, timeout=self.timeout)
        if r.status_code != 200:
            raise GraphError(f"Autenticazione Microsoft Graph fallita (HTTP {r.status_code}).")
        self._token = r.json()["access_token"]

    def _request(self, method: str, url: str, **kwargs):
        if not self._token:
            self._authenticate()
        if url.startswith("/"):
            url = GRAPH + url
        headers = {"Authorization": f"Bearer {self._token}"}
        headers.update(kwargs.pop("headers", {}))
        r = self.session.request(method, url, headers=headers, timeout=self.timeout, **kwargs)
        if r.status_code == 401:
            self._authenticate()
            headers["Authorization"] = f"Bearer {self._token}"
            r = self.session.request(method, url, headers=headers, timeout=self.timeout, **kwargs)
        return r

    # --- SharePoint ---------------------------------------------------------------------
    def site_id(self, hostname: str, site_path: str) -> str:
        path = site_path if site_path.startswith("/") else "/" + site_path
        r = self._request("GET", f"/sites/{hostname}:{path}")
        if r.status_code != 200:
            raise GraphError(f"Sito SharePoint non trovato (HTTP {r.status_code}).")
        return r.json()["id"]

    def upload_file(self, site_id: str, folder: str, filename: str, data: bytes,
                    content_type: str = "application/octet-stream") -> str:
        """Carica un file nella libreria documenti predefinita del sito. Ritorna l'URL del file."""
        rel = urllib.parse.quote(f"{folder.strip('/')}/{filename}")
        if len(data) <= SIMPLE_UPLOAD_LIMIT:
            r = self._request("PUT", f"/sites/{site_id}/drive/root:/{rel}:/content", data=data,
                              headers={"Content-Type": content_type})
            if r.status_code not in (200, 201):
                raise GraphError(f"Caricamento su SharePoint fallito (HTTP {r.status_code}).")
            return r.json().get("webUrl", "")
        s = self._request("POST", f"/sites/{site_id}/drive/root:/{rel}:/createUploadSession",
                          json={"item": {"@microsoft.graph.conflictBehavior": "replace"}})
        if s.status_code != 200:
            raise GraphError(f"Sessione di caricamento SharePoint fallita (HTTP {s.status_code}).")
        url, last = s.json()["uploadUrl"], None
        for start in range(0, len(data), CHUNK):
            chunk = data[start:start + CHUNK]
            last = self.session.put(url, data=chunk, timeout=self.timeout, headers={
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {start}-{start + len(chunk) - 1}/{len(data)}"})
            if last.status_code not in (200, 201, 202):
                raise GraphError(f"Caricamento a blocchi fallito (HTTP {last.status_code}).")
        return last.json().get("webUrl", "")

    # --- Posta --------------------------------------------------------------------------
    def list_messages(self, user: str, folder: str, since_iso: str, top: int = 25) -> list:
        """Messaggi ricevuti da `since_iso` in una cartella ('inbox', 'junkemail')."""
        query = urllib.parse.urlencode({
            "$filter": f"receivedDateTime ge {since_iso}", "$orderby": "receivedDateTime desc", "$top": top,
            "$select": "id,subject,receivedDateTime,internetMessageHeaders,body"}, quote_via=urllib.parse.quote)
        r = self._request("GET", f"/users/{urllib.parse.quote(user)}/mailFolders/{folder}/messages?{query}")
        if r.status_code != 200:
            raise GraphError(f"Lettura casella {user}/{folder} fallita (HTTP {r.status_code}).")
        return r.json().get("value", [])

    def send_mail(self, sender: str, to: list, subject: str, html: str):
        body = {"message": {"subject": subject, "body": {"contentType": "HTML", "content": html},
                            "toRecipients": [{"emailAddress": {"address": a}} for a in to]},
                "saveToSentItems": False}
        r = self._request("POST", f"/users/{urllib.parse.quote(sender)}/sendMail", json=body)
        if r.status_code not in (200, 202):
            raise GraphError(f"Invio notifica fallito (HTTP {r.status_code}).")
