"""Interfaccia a riga di comando: python -m email_qa <comando>."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import EmailQAAgent
from .bench import format_bench, run_bench
from .config import load_config
from .llm import LLMClient
from .mc import MarketingCloud, MarketingCloudError
from .metrics import compare, format_comparison
from .pipeline import QASession

SEV_ORDER = {"none": 99, "bassa": 1, "media": 2, "alta": 3}


def load_source(spec: str, cfg: dict):
    """Ritorna (nome, html, sorgente). spec = percorso file oppure mc:ID / mc:name:Nome."""
    if spec.startswith("mc:"):
        mc = cfg["marketing_cloud"]
        client = MarketingCloud(mc["subdomain"], mc["client_id"], mc["client_secret"], mc["account_id"])
        name, html = client.fetch_email(spec)
        return name, html, spec
    path = Path(spec)
    if not path.exists():
        raise FileNotFoundError(f"File non trovato: {spec}")
    return path.stem, path.read_text(encoding="utf-8"), str(path)


def _apply_overrides(cfg: dict, args) -> dict:
    if getattr(args, "clients", None):
        cfg["clients"] = [c.strip() for c in args.clients.split(",") if c.strip()]
    if getattr(args, "subscriber", None):
        cfg["subscriber"] = args.subscriber
    if getattr(args, "stub_images", False):
        cfg["stub_images"] = True
    return cfg


def _print_result(session: QASession, paths: dict, args) -> int:
    from .analyzer import summarize
    counts = summarize(session.base_findings)
    print(f"\nEmail: {session.name}  ·  modalita': {session.mode}")
    for c, v in session.verdicts().items():
        print(f"  {session.kb['clients'][c]:<42} {v}")
    print(f"Problemi: {counts['alta']} alta, {counts['media']} media, {counts['bassa']} bassa")
    if session.fixed_html:
        after = summarize(session.findings)
        print(f"Dopo le correzioni verificate: {after['alta']} alta, {after['media']} media, {after['bassa']} bassa")
    for note in session.notes:
        print(f"  ! {note}")
    print(f"Tempo totale: {session.timer.total:.1f} s")
    print(f"Report: {paths['html']}")
    if paths.get("sharepoint_url"):
        print(f"SharePoint: {paths['sharepoint_url']}")
    threshold = SEV_ORDER[getattr(args, "fail_on", "none")]
    worst = max((SEV_ORDER[f.severity] for f in session.base_findings), default=0)
    return 1 if worst >= threshold else 0


def cmd_check(args) -> int:
    cfg = _apply_overrides(load_config(args.config), args)
    name, html, source = load_source(args.source, cfg)
    session = QASession(cfg, name, html, source, args.out)
    session.analyze()
    if not args.no_render:
        session.render()
    if args.links:
        session.check_links()
    if args.seed:
        session.seed_test()
    paths = session.finalize(mode="deterministico", upload=args.upload)
    return _print_result(session, paths, args)


def cmd_agent(args) -> int:
    cfg = _apply_overrides(load_config(args.config), args)
    name, html, source = load_source(args.source, cfg)
    session = QASession(cfg, name, html, source, args.out)
    lc = cfg["llm"]
    llm = LLMClient(lc["base_url"], lc["model"], lc["api_key"], lc["timeout"])
    if not lc["enabled"] or not llm.available():
        if args.no_fallback:
            print(f"Errore: il modello {lc['model']} non risponde su {lc['base_url']}.", file=sys.stderr)
            return 2
        print(f"Attenzione: il modello {lc['model']} non risponde su {lc['base_url']}: uso la modalita' deterministica.",
              file=sys.stderr)
        session.analyze()
        session.render()
        if args.links:
            session.check_links()
        mode = "deterministico (AI non disponibile)"
    else:
        agent = EmailQAAgent(session, llm, lc["max_steps"], lc["vision"])
        info = agent.run()
        if args.seed and not session.seeded:
            session.seed_test()
        print(f"Agente AI: {info['steps']} chiamate agli strumenti ({', '.join(info['tools'])})")
        if info["completed_by_ai"]:
            mode = f"agente AI ({lc['model']})"
        else:
            mode = f"deterministico (agente AI {lc['model']} non completato)"
            if args.no_fallback:
                paths = session.finalize(mode=mode, upload=args.upload)
                _print_result(session, paths, args)
                print(f"Errore: l'agente AI ({lc['model']}) non ha completato il report.", file=sys.stderr)
                return 2
    paths = session.finalize(mode=mode, upload=args.upload)
    return _print_result(session, paths, args)


def cmd_bench(args) -> int:
    res = run_bench(args.dir)
    print(format_bench(res))
    return 0 if res["casi"] and res["casi_corretti"] == res["casi"] else 1


def cmd_tempi(args) -> int:
    cfg = load_config(args.config)
    res = compare(cfg["metrics_dir"], cfg["metrics"]["operator_overhead_minutes"], args.baseline_minuti)
    print(format_comparison(res))
    return 0


def cmd_kb_update(_args) -> int:
    from .kb_build import main
    return main()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="email_qa", description="Agente QA per email Marketing Cloud sui principali provider di posta.")
    p.add_argument("--config", help="percorso di config.yaml (predefinito: ./config.yaml se esiste)")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("source", help="file HTML oppure mc:<ID asset> / mc:name:<nome asset>")
        sp.add_argument("--clients", help="elenco separato da virgole (gmail,outlook_desktop,outlook_web,apple_mail,yahoo)")
        sp.add_argument("--subscriber", help="CSV:ContactKey per personalizzare l'anteprima")
        sp.add_argument("--links", action="store_true", help="verifica anche i link (richiede rete)")
        sp.add_argument("--seed", action="store_true", help="invio reale alle caselle di test e controllo ricezione")
        sp.add_argument("--upload", action="store_true", help="carica il report su SharePoint")
        sp.add_argument("--out", help="cartella di output")
        sp.add_argument("--stub-images", action="store_true", help="immagini sostituite da segnaposto (offline)")
        sp.add_argument("--fail-on", choices=["none", "bassa", "media", "alta"], default="none",
                        help="codice di uscita 1 se esiste un problema almeno di questa gravita'")

    c = sub.add_parser("check", help="controllo deterministico (senza AI)")
    common(c)
    c.add_argument("--no-render", action="store_true", help="salta le anteprime")
    c.set_defaults(func=cmd_check)

    a = sub.add_parser("agent", help="agente AI che pilota il controllo")
    common(a)
    a.add_argument("--no-fallback", action="store_true", help="errore (codice 2) se il modello non risponde o non completa il report")
    a.set_defaults(func=cmd_agent)

    b = sub.add_parser("bench", help="verifica di accuratezza sul golden set")
    b.add_argument("--dir", default=str(Path(__file__).resolve().parent.parent / "esempi" / "golden"))
    b.set_defaults(func=cmd_bench)

    t = sub.add_parser("tempi", help="confronto tempi manuale vs automatico")
    t.add_argument("--baseline-minuti", type=float, help="tempo manuale medio da usare al posto di baseline_manuale.csv")
    t.set_defaults(func=cmd_tempi)

    k = sub.add_parser("kb-update", help="aggiorna la base di conoscenza da Can I email")
    k.set_defaults(func=cmd_kb_update)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, MarketingCloudError, RuntimeError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
