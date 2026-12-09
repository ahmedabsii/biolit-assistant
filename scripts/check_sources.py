#!/usr/bin/env python3
"""Phase 1 gate: confirm every source BioLit depends on is reachable before downloading anything.

Checks: Europe PMC search (hit count + licence), Europe PMC full-text download + parse,
PubMed E-utilities, OpenRouter model list (and whether the configured free models still exist).
Writes data/reports/access_report.json. Exit code 1 if any required check fails.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.config import data_path, ensure_dir, load_config  # noqa: E402
from biolit.jats import parse_jats  # noqa: E402
from biolit.sources import EuropePMC, Http, build_query, openrouter_models, pubmed_esearch  # noqa: E402


def timed(fn):
    start = time.monotonic()
    try:
        return fn(), round(time.monotonic() - start, 2), None
    except Exception as exc:  # noqa: BLE001 - every failure is reported, not raised
        return None, round(time.monotonic() - start, 2), exc


def status_of(err) -> int | None:
    resp = getattr(err, "response", None)
    return getattr(resp, "status_code", None)


def main() -> int:
    cfg = load_config()
    http = Http(cfg)
    epmc = EuropePMC(http)
    checks: list[dict] = []

    # 1. Europe PMC search: enough CC BY papers for the target corpus
    data, secs, err = timed(lambda: epmc.search(build_query(cfg), page_size=5))
    sample_pmcid = None
    if err:
        checks.append({"name": "europepmc_search", "ok": False, "status": status_of(err), "latency_s": secs,
                       "detail": repr(err)})
    else:
        recs = data.get("resultList", {}).get("result", [])
        hits = int(data.get("hitCount", 0))
        cc_by = sum((r.get("license") or "").lower() == "cc by" for r in recs)
        sample_pmcid = next((r.get("pmcid") for r in recs if r.get("pmcid")), None)
        ok = hits >= cfg["corpus"]["target_papers"] and recs and cc_by == len(recs)
        checks.append({"name": "europepmc_search", "ok": bool(ok), "status": 200, "latency_s": secs,
                       "detail": f"hitCount={hits}; licence 'cc by' on {cc_by}/{len(recs)} sample records"})

    # 2. Europe PMC full text: downloadable and parseable
    if sample_pmcid:
        xml, secs, err = timed(lambda: epmc.fulltext_xml(sample_pmcid))
        if err:
            checks.append({"name": "europepmc_fulltext", "ok": False, "status": status_of(err), "latency_s": secs,
                           "detail": f"{sample_pmcid}: {err!r}"})
        else:
            try:
                parsed = parse_jats(xml)
                ok = bool(parsed["sections"]) and parsed["body_words"] > 0
                detail = (f"{sample_pmcid}: {len(xml)} bytes, {len(parsed['sections'])} sections, "
                          f"{parsed['body_words']} body words")
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, f"{sample_pmcid}: parse failed: {exc!r}"
            checks.append({"name": "europepmc_fulltext", "ok": ok, "status": 200, "latency_s": secs,
                           "detail": detail})
    else:
        checks.append({"name": "europepmc_fulltext", "ok": False, "status": None, "latency_s": 0,
                       "detail": "skipped: search returned no PMCID"})

    # 3. PubMed E-utilities (named in the proposal; cross-check source)
    data, secs, err = timed(lambda: pubmed_esearch(http, f"\"{cfg['corpus']['topic']}\" AND open access[filter]"))
    if err:
        checks.append({"name": "pubmed_eutils", "ok": False, "status": status_of(err), "latency_s": secs,
                       "detail": repr(err)})
    else:
        count = int(data.get("esearchresult", {}).get("count", 0))
        checks.append({"name": "pubmed_eutils", "ok": count > 0, "status": 200, "latency_s": secs,
                       "detail": f"PMC open-access count={count}"})

    # 4. OpenRouter: reachable, and are the configured free models still listed?
    models, secs, err = timed(lambda: openrouter_models(http))
    if err:
        checks.append({"name": "openrouter_models", "ok": False, "status": status_of(err), "latency_s": secs,
                       "detail": repr(err)})
    else:
        ids = {m.get("id") for m in models}
        free = sum(1 for m in models if str(m.get("id", "")).endswith(":free"))
        wanted = cfg["llm"]["models"]
        missing = [m for m in wanted if m not in ids]
        detail = f"{len(models)} models, {free} free; configured available: {len(wanted) - len(missing)}/{len(wanted)}"
        if missing:
            detail += f"; MISSING: {', '.join(missing)} (update [llm].models in config.toml)"
        checks.append({"name": "openrouter_models", "ok": len(missing) < len(wanted), "status": 200,
                       "latency_s": secs, "detail": detail, "warn": bool(missing)})

    report = {"checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "checks": checks}
    out = ensure_dir(data_path("reports")) / "access_report.json"
    out.write_text(json.dumps(report, indent=2))

    width = max(len(c["name"]) for c in checks)
    for c in checks:
        mark = "PASS" if c["ok"] and not c.get("warn") else ("WARN" if c["ok"] else "FAIL")
        print(f"{mark}  {c['name']:<{width}}  HTTP {c['status']}  {c['latency_s']:>6}s  {c['detail']}")
    all_ok = all(c["ok"] for c in checks)
    print(f"\n{'ALL SOURCES REACHABLE' if all_ok else 'ACCESS CHECK FAILED'} -> {out.relative_to(Path.cwd()) if out.is_relative_to(Path.cwd()) else out}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
