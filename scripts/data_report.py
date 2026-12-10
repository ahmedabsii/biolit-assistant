#!/usr/bin/env python3
"""Phase 4 gate: is the corpus clean and ready for RAG?

Writes data/reports/data_report.md and exits 0 only if every gate passes:
  G1  450-550 papers
  G2  100% of papers have pmcid, title, authors, year and licence "cc by"
  G3  fetch + parse failures < 5% of metadata records
  G4  spot check: for 10 random papers, the stored title and abstract match a fresh Europe PMC response
"""

from __future__ import annotations

import json
import random
import re
import statistics
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.config import data_path, ensure_dir, load_config  # noqa: E402
from biolit.sources import EuropePMC, Http, clean_text  # noqa: E402

REQUIRED = ("pmcid", "title", "authors", "year", "license")
OPTIONAL = ("doi", "journal", "abstract", "url")


def norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, norm(a), norm(b), autojunk=False).ratio()


def spot_check(epmc: EuropePMC, papers: list[dict], n: int = 10, seed: int = 42) -> list[dict]:
    sample = random.Random(seed).sample(papers, min(n, len(papers)))

    def check(p: dict) -> dict:
        row = {"pmcid": p["pmcid"], "title": p["title"][:90]}
        try:
            data = epmc.search(f"PMCID:{p['pmcid']}", page_size=1)
            rec = (data.get("resultList", {}).get("result") or [{}])[0]
            api_title = clean_text(rec.get("title")).rstrip(".")
            api_abs = clean_text(rec.get("abstractText"))
            row["title_sim"] = round(similarity(p["title"], api_title), 3)
            row["abstract_sim"] = round(similarity(p["abstract"], api_abs), 3) if api_abs and p["abstract"] else None
            row["ok"] = row["title_sim"] >= 0.9 and (row["abstract_sim"] is None or row["abstract_sim"] >= 0.8)
        except Exception as exc:  # noqa: BLE001
            row.update(title_sim=None, abstract_sim=None, ok=False, error=repr(exc)[:200])
        first = p["sections"][0] if p["sections"] else {"title": "", "text": ""}
        row["sections"] = [s["title"] for s in p["sections"]][:8]
        row["first_text"] = first["text"][:220]
        return row

    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(check, sample))


def main() -> int:
    cfg = load_config()
    papers = [json.loads(line) for line in open(data_path("papers.jsonl"), encoding="utf-8") if line.strip()]
    manifest = json.loads(data_path("manifest.json").read_text())
    counts = manifest["counts"]

    n = len(papers)
    missing = {f: sum(1 for p in papers if not p.get(f)) for f in REQUIRED + OPTIONAL}
    licences = Counter(p.get("license") for p in papers)
    years = Counter((p["year"] // 5) * 5 for p in papers if p.get("year"))
    words = [p["body_words"] for p in papers]
    nsec = [len(p["sections"]) for p in papers]
    types = Counter(t for p in papers for t in p.get("pub_types", []))
    failed = counts["fetch_failed"] + counts.get("parse_failed", 0)
    fail_rate = failed / max(counts["metadata_records"], 1)

    spots = spot_check(EuropePMC(Http(cfg)), papers)

    target = cfg["corpus"]["target_papers"]
    lo, hi = int(target * 0.9), int(target * 1.1)
    gates = [
        (f"G1 {lo}-{hi} papers", lo <= n <= hi, f"{n} papers"),
        ("G2 required fields 100% complete", all(missing[f] == 0 for f in REQUIRED) and licences == Counter({"cc by": n}),
         ", ".join(f"{f} missing {missing[f]}" for f in REQUIRED) + f"; licences {dict(licences)}"),
        ("G3 fetch+parse failures < 5%", fail_rate < 0.05, f"{failed}/{counts['metadata_records']} = {fail_rate:.1%}"),
        ("G4 spot check vs Europe PMC", all(s["ok"] for s in spots), f"{sum(s['ok'] for s in spots)}/{len(spots)} match"),
    ]
    ready = all(ok for _, ok, _ in gates)

    md = [f"# BioLit data readiness report\n",
          f"- Query: `{manifest['query']}`",
          f"- Snapshot: {manifest['created_at']} · years {manifest['year_range']}",
          f"- Counts: `{json.dumps(counts)}`\n",
          "## Gates\n", "| Gate | Result | Detail |", "|---|---|---|"]
    md += [f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |" for name, ok, detail in gates]
    md += [f"\n**Data ready for RAG: {'YES' if ready else 'NO'}**\n",
           "## Corpus profile\n",
           f"- Body words: min {min(words)}, median {int(statistics.median(words))}, mean {int(statistics.mean(words))}, max {max(words)}",
           f"- Sections per paper: median {int(statistics.median(nsec))}",
           f"- Optional fields missing: " + ", ".join(f"{f} {missing[f]}" for f in OPTIONAL),
           "- Papers by 5-year period: " + ", ".join(f"{y}-{y+4}: {c}" for y, c in sorted(years.items())),
           "- Top publication types: " + ", ".join(f"{t} ({c})" for t, c in types.most_common(6)),
           "- Skipped: " + ", ".join(f"{r} {c}" for r, c in Counter(s['reason'] for s in manifest['skipped']).items()),
           "\n## Spot check (10 random papers, seed 42)\n",
           "| PMCID | Title sim | Abstract sim | OK | Sections (first 8) |", "|---|---|---|---|---|"]
    for s in spots:
        md.append(f"| [{s['pmcid']}](https://europepmc.org/article/PMC/{s['pmcid']}) | {s['title_sim']} | "
                  f"{s['abstract_sim']} | {'yes' if s['ok'] else 'NO'} | {' · '.join(s['sections'])} |")
    md.append("\n### First body text of each sampled paper\n")
    for s in spots:
        md.append(f"- **{s['title']}**: {s['first_text']}…")

    out = ensure_dir(data_path("reports")) / "data_report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    for name, ok, detail in gates:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    print(f"\nDATA READY FOR RAG: {'YES' if ready else 'NO'} -> data/reports/data_report.md")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
