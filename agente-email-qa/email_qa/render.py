"""Rendering locale (Playwright/Chromium) delle email emulate per client e dimensione schermo."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .emulate import CLIENT_VIEWPORTS, emulate
from .kb import load_kb

VIEWPORTS = {"desktop": {"width": 800, "scale": 1}, "mobile": {"width": 390, "scale": 2}}
MAX_HEIGHT = 9000


@dataclass
class Screenshot:
    client: str
    viewport: str
    width: int
    dark: bool
    path: str
    height: int = 0

    @property
    def label(self) -> str:
        return f"{self.client} · {self.viewport}{' · dark' if self.dark else ''}"

    def to_dict(self) -> dict:
        return {"client": self.client, "viewport": self.viewport, "width": self.width,
                "dark": self.dark, "path": self.path, "height": self.height}


def _placeholder_svg(url: str) -> bytes:
    name = re.sub(r"[?#].*$", "", url).rsplit("/", 1)[-1][:40] or "immagine"
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="300">'
           '<rect width="100%" height="100%" fill="#c9d3d8"/>'
           f'<text x="50%" y="50%" font-family="Arial" font-size="22" fill="#52616b" text-anchor="middle">{name}</text></svg>')
    return svg.encode("utf-8")


def _launch(playwright, browser_cfg: dict):
    args = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
    cfg = browser_cfg or {}
    errors = []
    attempts = []
    if cfg.get("executable_path"):
        attempts.append({"executable_path": cfg["executable_path"]})
    attempts.append({"channel": cfg.get("channel", "chrome")})
    attempts.append({"channel": "msedge"})
    attempts.append({})
    for kwargs in attempts:
        try:
            return playwright.chromium.launch(args=args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - proviamo il successivo
            errors.append(str(exc).splitlines()[0])
    raise RuntimeError("Nessun browser disponibile per il rendering (installa Chrome/Edge o esegui "
                       "'playwright install chromium'): " + " | ".join(errors))


def render_all(html: str, clients: list, outdir, kb: dict | None = None, viewports: dict | None = None,
               stub_images: bool = False, dark_clients: tuple = ("apple_mail",), browser_cfg: dict | None = None) -> list:
    from playwright.sync_api import sync_playwright

    kb = kb or load_kb()
    viewports = viewports or VIEWPORTS
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    shots = []
    with sync_playwright() as pw:
        browser = _launch(pw, browser_cfg or {})
        try:
            for client in clients:
                client_html = emulate(html, client, kb)
                plan = [(vp, False) for vp in CLIENT_VIEWPORTS.get(client, ["desktop"])]
                if client in dark_clients:
                    plan.append(("desktop", True))
                for vp_name, dark in plan:
                    vp = viewports[vp_name]
                    ctx = browser.new_context(viewport={"width": vp["width"], "height": 900},
                                              device_scale_factor=vp["scale"], java_script_enabled=False,
                                              color_scheme="dark" if dark else "light")
                    page = ctx.new_page()
                    if stub_images:
                        page.route("**/*", lambda route: route.fulfill(
                            status=200, content_type="image/svg+xml", body=_placeholder_svg(route.request.url))
                            if route.request.resource_type == "image" and not route.request.url.startswith("data:")
                            else route.continue_())
                    page.set_content(client_html, wait_until="load", timeout=45000)
                    name = f"{client}_{vp_name}{'_dark' if dark else ''}.jpg"
                    path = outdir / name
                    height = page.evaluate("document.documentElement.scrollHeight")
                    page.screenshot(path=str(path), full_page=height <= MAX_HEIGHT, type="jpeg", quality=80,
                                    clip=None if height <= MAX_HEIGHT else
                                    {"x": 0, "y": 0, "width": vp["width"], "height": MAX_HEIGHT})
                    shots.append(Screenshot(client, vp_name, vp["width"], dark, str(path), min(height, MAX_HEIGHT)))
                    ctx.close()
        finally:
            browser.close()
    return shots
