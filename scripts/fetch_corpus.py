#!/usr/bin/env python3
"""Phases 2-3: collect the corpus from Europe PMC, then parse and clean it.

1. Metadata: page through the configured query (most-cited first), drop editorials/errata,
   save data/metadata.jsonl.
2. Full text: download JATS XML in parallel to data/raw/xml/<PMCID>.xml. Files already on disk are
   skipped, so the script is safe to rerun after an interruption or failures.
3. Parse and clean: keep CC BY papers with >= min_body_words of body text, dedupe by DOI, keep the
   first `target_papers` in citation order. Writes data/papers.jsonl and data/manifest.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.config import data_path, ensure_dir, load_config  # noqa: E402
from biolit.jats import parse_jats  # noqa: E402
from biolit.sources import (EuropePMC, Http, build_query, is_excluded_type, pmc_efetch,  # noqa: E402
                            record_to_meta)


def log(msg: str) -> None:
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def collect_metadata(epmc: EuropePMC, cfg: dict, limit: int) -> tuple[list[dict], list[dict]]:
    query = build_query(cfg)
    excluded_types = cfg["corpus"]["exclude_pub_types"]
    kept, skipped, seen = [], [], set()
    log(f"searching Europe PMC: {query}")
    for rec in epmc.iter_search(query, page_size=500):
        pmcid = rec.get("pmcid")
        if not pmcid or pmcid in seen:
            continue
        seen.add(pmcid)
        bad = is_excluded_type(rec, excluded_types)
        if bad:
            skipped.append({"pmcid": pmcid, "reason": "excluded_pub_type", "detail": bad})
            continue
        kept.append(record_to_meta(rec))
        if len(kept) % 100 == 0:
            log(f"  metadata: {len(kept)} records")
        if len(kept) >= limit:
            break
    return kept, skipped


def save_xml(xml_dir: Path, pmcid: str, xml: bytes) -> None:
    if b"<body" not in xml:
        raise ValueError("full text has no <body>")
    tmp = xml_dir / f"{pmcid}.xml.part"
    tmp.write_bytes(xml)
    tmp.replace(xml_dir / f"{pmcid}.xml")


def download_ncbi(cfg: dict, todo: list[str], xml_dir: Path, origin: dict, batch: int = 20) -> None:
    """Fast path: NCBI PMC efetch, `batch` articles per request, <= 2 requests/s (NCBI allows 3 without a key)."""
    ncbi_cfg = {**cfg, "http": {**cfg["http"], "max_requests_per_s": 2}}
    http = Http(ncbi_cfg)
    start, got = time.monotonic(), 0
    for i in range(0, len(todo), batch):
        part = todo[i:i + batch]
        try:
            articles = pmc_efetch(http, part)
        except Exception as exc:  # noqa: BLE001 - whole batch falls back to Europe PMC
            log(f"  NCBI batch {i // batch + 1} failed ({exc!r:.120}); will fall back to Europe PMC")
            continue
        for pmcid in part:
            xml = articles.get(pmcid)
            if xml is None:
                continue
            try:
                save_xml(xml_dir, pmcid, xml)
                origin[pmcid] = "ncbi_pmc_efetch"
                got += 1
            except ValueError:
                pass  # no body in NCBI copy: Europe PMC fallback
        log(f"  NCBI: {got}/{min(i + batch, len(todo))} saved, elapsed {time.monotonic() - start:.0f}s")


def download_all(cfg: dict, epmc: EuropePMC, metas: list[dict], xml_dir: Path, workers: int,
                 origin: dict) -> list[dict]:
    for stale in xml_dir.glob("*.part"):
        stale.unlink()
    todo = [m["pmcid"] for m in metas if not (xml_dir / f"{m['pmcid']}.xml").exists()]
    log(f"full text: {len(metas) - len(todo)} cached, {len(todo)} to download")
    if todo:
        download_ncbi(cfg, todo, xml_dir, origin)
    todo = [p for p in todo if not (xml_dir / f"{p}.xml").exists()]
    failures: list[dict] = []
    if not todo:
        return failures
    log(f"Europe PMC fallback: {len(todo)} papers with {workers} workers")

    def fetch(pmcid: str) -> str:
        save_xml(xml_dir, pmcid, epmc.fulltext_xml(pmcid))
        origin[pmcid] = "europepmc_fulltextxml"
        return pmcid

    start, done = time.monotonic(), 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch, p): p for p in todo}
        for fut in as_completed(futures):
            pmcid = futures[fut]
            done += 1
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001 - logged and skipped
                failures.append({"pmcid": pmcid, "reason": "fetch_failed", "detail": repr(exc)[:300]})
            if done % 20 == 0 or done == len(todo):
                elapsed = time.monotonic() - start
                eta = elapsed / done * (len(todo) - done)
                log(f"  downloaded {done}/{len(todo)} (failures {len(failures)}), "
                    f"elapsed {elapsed/60:.1f} min, eta {eta/60:.1f} min")
    return failures


def build_papers(cfg: dict, metas: list[dict], xml_dir: Path) -> tuple[list[dict], list[dict], int]:
    min_words = cfg["corpus"]["min_body_words"]
    target = cfg["corpus"]["target_papers"]
    papers, skipped, dois = [], [], set()
    unused = 0
    for meta in metas:
        pmcid = meta["pmcid"]
        path = xml_dir / f"{pmcid}.xml"
        if not path.exists():
            continue  # already recorded as fetch_failed
        if len(papers) >= target:
            unused += 1
            continue
        if meta["license"] != "cc by":
            skipped.append({"pmcid": pmcid, "reason": "non_cc_by", "detail": meta["license"]})
            continue
        try:
            parsed = parse_jats(path.read_bytes())
        except Exception as exc:  # noqa: BLE001
            skipped.append({"pmcid": pmcid, "reason": "parse_failed", "detail": repr(exc)[:300]})
            continue
        if parsed["body_words"] < min_words:
            skipped.append({"pmcid": pmcid, "reason": "too_short", "detail": f"{parsed['body_words']} words"})
            continue
        doi = meta["doi"].lower()
        if doi and doi in dois:
            skipped.append({"pmcid": pmcid, "reason": "duplicate_doi", "detail": doi})
            continue
        dois.add(doi)
        paper = {k: v for k, v in meta.items() if k != "abstract_api"}
        paper["title"] = meta["title"] or parsed["title"]
        paper["abstract"] = parsed["abstract"] or meta["abstract_api"]
        paper["sections"] = parsed["sections"]
        paper["body_words"] = parsed["body_words"]
        papers.append(paper)
    return papers, skipped, unused


def main() -> int:
    cfg = load_config()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=cfg["corpus"]["fetch_limit"], help="metadata records to fetch")
    ap.add_argument("--workers", type=int, default=cfg["corpus"]["workers"])
    ap.add_argument("--refresh-metadata", action="store_true", help="re-run the search even if metadata exists")
    args = ap.parse_args()

    ensure_dir(data_path("reports"))
    xml_dir = ensure_dir(data_path("raw", "xml"))
    meta_path = data_path("metadata.jsonl")
    manifest_path = data_path("manifest.json")
    epmc = EuropePMC(Http(cfg))
    query = build_query(cfg)

    old_manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    metas = read_jsonl(meta_path)
    type_skips = old_manifest.get("type_skips", [])
    query_changed = bool(old_manifest) and old_manifest.get("query") != query
    if args.refresh_metadata or len(metas) < args.limit or query_changed:
        metas, type_skips = collect_metadata(epmc, cfg, args.limit)
        write_jsonl(meta_path, metas)
        log(f"metadata saved: {len(metas)} records ({len(type_skips)} excluded by publication type)")
    else:
        metas = metas[: args.limit]
        log(f"metadata reused: {len(metas)} records from {meta_path.name}")

    origin_path = data_path("raw", "fulltext_origin.json")
    origin = json.loads(origin_path.read_text()) if origin_path.exists() else {}
    try:
        fetch_failures = download_all(cfg, epmc, metas, xml_dir, args.workers, origin)
    finally:
        # files cached before origin tracking existed came from Europe PMC's per-paper endpoint
        for m in metas:
            if (xml_dir / f"{m['pmcid']}.xml").exists():
                origin.setdefault(m["pmcid"], "europepmc_fulltextxml")
        origin_path.write_text(json.dumps(origin, indent=1, sort_keys=True))
    # a failure from an earlier run whose file now exists is no longer a failure
    fetch_failures = [f for f in fetch_failures if not (xml_dir / f"{f['pmcid']}.xml").exists()]
    for m in metas:
        if not (xml_dir / f"{m['pmcid']}.xml").exists() and not any(f["pmcid"] == m["pmcid"] for f in fetch_failures):
            fetch_failures.append({"pmcid": m["pmcid"], "reason": "fetch_failed", "detail": "missing after run"})

    log("parsing and cleaning")
    papers, parse_skips, unused = build_papers(cfg, metas, xml_dir)
    for p in papers:
        p["fulltext_source"] = origin.get(p["pmcid"], "")
    write_jsonl(data_path("papers.jsonl"), papers)

    skipped = fetch_failures + parse_skips
    years = [p["year"] for p in papers if p.get("year")]
    counts = {
        "metadata_records": len(metas),
        "excluded_pub_type": len(type_skips),
        "downloaded": len(metas) - len(fetch_failures),
        "fetch_failed": len(fetch_failures),
        "attempted_for_corpus": len(papers) + len(parse_skips),
        **{r: sum(s["reason"] == r for s in parse_skips)
           for r in ("parse_failed", "non_cc_by", "too_short", "duplicate_doi")},
        "papers": len(papers),
        "unused_over_target": unused,
        "total_body_words": sum(p["body_words"] for p in papers),
        "fulltext_from_ncbi": sum(p["fulltext_source"] == "ncbi_pmc_efetch" for p in papers),
        "fulltext_from_europepmc": sum(p["fulltext_source"] == "europepmc_fulltextxml" for p in papers),
    }
    manifest = {
        "source": ("Metadata and licences: Europe PMC REST API. Full text (JATS XML): NCBI PMC E-utilities efetch, "
                   "falling back to Europe PMC fullTextXML."),
        "topic": cfg["corpus"]["topic"],
        "query": query,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "counts": counts,
        "year_range": [min(years), max(years)] if years else None,
        "skipped": skipped,
        "type_skips": type_skips,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    log(f"done: {len(papers)} papers -> data/papers.jsonl; counts {json.dumps(counts)}")
    return 0 if papers else 1


if __name__ == "__main__":
    sys.exit(main())
