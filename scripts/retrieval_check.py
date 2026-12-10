#!/usr/bin/env python3
"""Phase 5 gate (no LLM): for each test question, is the expected paper among the top-k retrieved chunks?

Reads eval/retrieval_r1.yaml (or --file), writes eval/results/retrieval_<name>.md. Exit 0 if hit rate >= --min-hits/total.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from biolit.config import load_config  # noqa: E402
from biolit.index import Index  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", default=str(ROOT / "eval" / "retrieval_r1.yaml"))
    ap.add_argument("--min-rate", type=float, default=0.8)
    args = ap.parse_args()

    cfg = load_config()
    k = cfg["index"]["top_k"]
    src = Path(args.file)
    # only cases with an expected paper (a question file may also hold no-evidence / medical cases)
    cases = [c for c in yaml.safe_load(src.read_text()) if c.get("expected_pmcids")]
    idx = Index(cfg)
    rows, hits = [], 0
    for c in cases:
        got = idx.retrieve(c["question"], k)
        pmcids = [g["metadata"]["pmcid"] for g in got]
        ranks = [pmcids.index(e) + 1 for e in c["expected_pmcids"] if e in pmcids]
        rank = min(ranks) if ranks else None
        hits += rank is not None
        rows.append((c, rank, got))
        print(f"{'HIT ' if rank else 'MISS'}  rank {rank or '-'}  {c['id']}: {c['question']}")

    rate = hits / len(cases)
    ok = rate >= args.min_rate
    md = ["# Retrieval check (no LLM)\n",
          f"- Model: `{cfg['index']['embedding_model']}`, top-{k}, chunks {cfg['index']['chunk_words']} words / "
          f"{cfg['index']['overlap_words']} overlap",
          f"- **Hit rate: {hits}/{len(cases)} = {rate:.0%}** (gate ≥ {args.min_rate:.0%}: {'PASS' if ok else 'FAIL'})\n",
          "| ID | Question | Expected | Rank | Top-1 retrieved |", "|---|---|---|---|---|"]
    for c, rank, got in rows:
        top = got[0]["metadata"]
        md.append(f"| {c['id']} | {c['question']} | {', '.join(c['expected_pmcids'])} | {rank or 'miss'} | "
                  f"{top['pmcid']}: {top['title'][:60]} |")
    out = ROOT / "eval" / "results" / f"retrieval_{src.stem.replace('questions_', '').replace('retrieval_', '')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nhit rate {hits}/{len(cases)} = {rate:.0%} -> {'PASS' if ok else 'FAIL'} ({out.relative_to(ROOT)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
