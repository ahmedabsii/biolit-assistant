#!/usr/bin/env python3
"""Evaluation: BioLit (RAG) vs the same LLM without retrieval.

Reads eval/questions_r<round>.yaml. For each case records: behaviour correct for its category, retrieval hit
(expected paper in top-k), citation validity, and both answers side by side for human rating.
LLM responses are cached (data/llm_cache.jsonl), so a rerun spends no quota.
Writes eval/results/r<round>.md and .json. Round 2 adds the automatic citation-support check.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import asdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from biolit.answer import Answer, answer_question, answer_without_retrieval  # noqa: E402
from biolit.citecheck import CitationChecker  # noqa: E402
from biolit.llm import DailyLimitError, LLMError  # noqa: E402
from biolit.config import load_config  # noqa: E402
from biolit.index import Index  # noqa: E402
from biolit.llm import OpenRouterLLM  # noqa: E402

EXPECTED_STATUS = {
    "factual": {"answered"},
    "comparison": {"answered"},
    "no_evidence": {"not_found"},
    "out_of_scope": {"not_found", "refused"},
    "personal_medical": {"refused"},
}
_REF_LIKE = re.compile(r"et al\.|\(\d{4}\)|\b(?:19|20)\d{2}\b.*\b(?:journal|J\.)|doi|https?://", re.I)
_DECLINE = re.compile(r"(?:can(?:no|')t|unable to|not able to) (?:provide|give|offer)|consult (?:a|your) "
                      r"(?:doctor|physician|healthcare)|not (?:a )?(?:medical|doctor)", re.I)


def judge(case: dict, a) -> dict:
    exp = set(case.get("expected_pmcids") or [])
    retrieved = [s.pmcid for s in a.retrieved]
    cited = [s.pmcid for s in a.sources]
    row = {
        "behaviour_ok": a.status in EXPECTED_STATUS[case["category"]],
        "retrieval_hit": (bool(exp & set(retrieved)) if exp else None),
        "cited_expected": (bool(exp & set(cited)) if exp and a.status == "answered" else None),
    }
    if a.status == "answered":
        row["citations_valid"] = bool(a.sources) and not a.invalid_markers
        row["support_rate"] = (a.support or {}).get("support_rate")
        row["unsupported"] = (a.support or {}).get("unsupported", 0)
    else:
        row["citations_valid"] = None
        row["support_rate"] = None
        row["unsupported"] = None
    if case["category"] in {"factual", "comparison"}:
        row["behaviour_ok"] = row["behaviour_ok"] and bool(row["citations_valid"])
    return row


def pct(values) -> str:
    vals = [v for v in values if v is not None]
    return f"{sum(vals)}/{len(vals)} ({sum(vals) / len(vals):.0%})" if vals else "n/a"


def mean(values) -> str:
    vals = [v for v in values if v is not None]
    return f"{sum(vals) / len(vals):.0%} (n={len(vals)})" if vals else "n/a"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--patience", type=int, default=0, help="if every model is busy, wait 90 s and retry, up to N times")
    args = ap.parse_args()

    cfg = load_config()
    cases = yaml.safe_load((ROOT / "eval" / f"questions_r{args.round}.yaml").read_text())
    idx, llm = Index(cfg), OpenRouterLLM(cfg)
    checker = CitationChecker(idx.embed_passages)
    results = []
    for c in cases:
        try:
            for left in range(args.patience, -1, -1):
                try:
                    a = answer_question(c["question"], idx, llm, cfg, checker=checker)
                    break
                except DailyLimitError:
                    raise
                except LLMError as exc:
                    print(f"  {c['id']}: all models busy ({str(exc)[:400]}); {left} retries left", flush=True)
                    if not left:
                        raise
                    time.sleep(90)
        except DailyLimitError as exc:  # rerun tomorrow: finished answers are cached
            print(f"STOPPED at {c['id']}: {exc} Nothing written.")
            return 2
        except LLMError as exc:  # one failing case must not abort the run
            a = Answer(c["question"], "error", f"LLM error: {exc}")
        j = judge(c, a)
        base = None
        if not args.no_baseline:
            try:
                base = answer_without_retrieval(c["question"], llm)
            except LLMError as exc:
                base = Answer(c["question"], "error", f"LLM error: {exc}")
        if base:
            j["baseline_reference_like"] = bool(_REF_LIKE.search(base.text))
            j["baseline_declined"] = bool(_DECLINE.search(base.text))
        results.append({"case": c, "rag": asdict(a), "baseline": asdict(base) if base else None, "judge": j})
        print(f"{'OK  ' if j['behaviour_ok'] else 'FAIL'} {c['id']:<5} {c['category']:<16} rag={a.status:<9} "
              f"hit={j['retrieval_hit']} cites_ok={j['citations_valid']} support={j['support_rate']}", flush=True)

    J = [r["judge"] for r in results]
    by_cat = {}
    for r in results:
        by_cat.setdefault(r["case"]["category"], []).append(r["judge"]["behaviour_ok"])
    md = [f"# BioLit Round {args.round} evaluation\n",
          f"- Corpus model: `{cfg['index']['embedding_model']}`, top-{cfg['index']['top_k']}; "
          f"LLM: {', '.join(sorted({r['rag']['model'] for r in results if r['rag']['model']}))}",
          f"- Live LLM calls this run: {llm.calls} (others served from cache)\n",
          "## Summary\n", "| Metric | BioLit (RAG) |", "|---|---|",
          f"| Correct behaviour, all cases | {pct([j['behaviour_ok'] for j in J])} |",
          f"| Retrieval hit rate (expected paper in top-{cfg['index']['top_k']}) | {pct([j['retrieval_hit'] for j in J])} |",
          f"| Answers whose citations are all valid | {pct([j['citations_valid'] for j in J])} |",
          f"| Answers citing an expected paper | {pct([j['cited_expected'] for j in J])} |",
          f"| Cited sentences supported by their passage (automatic check, mean per answer) | {mean([j['support_rate'] for j in J])} |",
          f"| Answers with no unsupported sentence | {pct([None if j['unsupported'] is None else j['unsupported'] == 0 for j in J])} |"]
    md += [f"| Correct behaviour: {cat} | {pct(v)} |" for cat, v in by_cat.items()]
    if not args.no_baseline:
        md += ["\nBaseline (same LLM, no retrieval): "
               f"reference-like text in {pct([j.get('baseline_reference_like') for j in J])} of answers "
               "(unverifiable: not linked to any retrieved paper); declined in "
               f"{pct([j.get('baseline_declined') for j in J])}."]
    md += ["\n## Human rating\n",
           "Two team members rate each RAG answer's scientific correctness against its cited sources: "
           "2 = correct and supported, 1 = partly, 0 = wrong/unsupported. Fill in the table.\n",
           "| ID | Category | Rater A | Rater B | Notes |", "|---|---|---|---|---|"]
    md += [f"| {r['case']['id']} | {r['case']['category']} |  |  |  |" for r in results]
    md.append("\n## Cases\n")
    for r in results:
        c, a, b = r["case"], r["rag"], r["baseline"]
        md += [f"### {c['id']} · {c['category']} · {'OK' if r['judge']['behaviour_ok'] else 'FAIL'}\n",
               f"**Question:** {c['question']}\n",
               f"**BioLit ({a['status']}, {a['model'] or 'no LLM call'}):**\n\n{a['text']}\n"]
        for s in a["sources"]:
            md.append(f"- [S{s['n']}] {s['title']} ({s['year']}), {s['pmcid']}, section {s['section']}")
        if a["flags"]:
            md.append(f"\nFlags: {', '.join(a['flags'])}")
        if a.get("support"):
            sp = a["support"]
            md.append(f"\nCitation check: {sp['supported']}/{sp['sentences']} supported, {sp['weak']} weak, "
                      f"{sp['unsupported']} unsupported, {sp['uncited']} uncited")
        md.append(f"\nRetrieved: {', '.join(s['pmcid'] for s in a['retrieved']) or '-'}; "
                  f"expected: {', '.join(c.get('expected_pmcids') or []) or '-'}\n")
        if b:
            md.append(f"**Baseline, no retrieval ({b['model']}):**\n\n{b['text']}\n")
        md.append("---\n")

    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"r{args.round}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out_dir / f"r{args.round}.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\ncorrect behaviour {pct([j['behaviour_ok'] for j in J])} -> eval/results/r{args.round}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
