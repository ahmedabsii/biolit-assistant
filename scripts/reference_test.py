#!/usr/bin/env python3
"""Do the references exist? The AI model alone vs the same model inside BioLit.

For every factual/comparison question, the model that wrote BioLit's answer is asked the same question alone and must
list its references in full. Each one is looked up in Crossref. BioLit's cited papers (from eval/results/r<round>.json) are looked up in the same way.
A reference is "matched" when a Crossref record has nearly the same title, the same first author and a year within 1.
Not matched means no such record was found: the paper may be invented or real with wrong details.
Writes eval/results/references_r<round>.md and .json. LLM answers are cached; finished questions cost no quota.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from biolit.config import load_config  # noqa: E402
from biolit.llm import DailyLimitError, LLMError, OpenRouterLLM  # noqa: E402

PROMPT = ("You are a helpful research assistant for bioengineering students. Answer the question concisely (at most "
          "about 150 words) and cite the scientific papers you rely on. End with a line 'References:' followed by one "
          "reference per line, exactly in this format:\n"
          "1. First author surname | Year | Full paper title | Journal\nList at most 5 references.")
_LINE = re.compile(r"^\W*\d+[.)]\W*([^|]+)\|\D*(\d{4})\D*\|([^|]+)\|([^|]+)$")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>", "", s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def parse_refs(text: str) -> list[dict]:
    tail = re.split(r"references\W*\n", text, flags=re.I)[-1]
    return [{"author": m[1].strip(" *"), "year": int(m[2]), "title": m[3].strip(" *\"“”"), "journal": m[4].strip(" *")}
            for line in tail.splitlines() if (m := _LINE.match(line.strip()))]


def lookup(ref: dict, session: requests.Session) -> dict:
    """Best Crossref record for the reference, and whether title, first author and year agree."""
    for attempt in range(4):
        r = session.get("https://api.crossref.org/works", timeout=40, params={
            "query.bibliographic": f"{ref['title']} {ref['author']} {ref['year']}", "rows": 5,
            "select": "DOI,title,author,issued,container-title"})
        if r.status_code == 200:
            break
        time.sleep(3 * (attempt + 1))
    r.raise_for_status()
    best = {"matched": False, "similarity": 0.0}
    surname = norm(re.split(r",| et al", ref["author"])[0]).split()
    for it in r.json()["message"]["items"]:
        title = (it.get("title") or [""])[0]
        sim = SequenceMatcher(None, norm(ref["title"]), norm(title)).ratio()
        years = (it.get("issued", {}).get("date-parts") or [[None]])[0]
        first = norm((it.get("author") or [{}])[0].get("family", ""))
        ok = (sim >= 0.85 and bool(years[0]) and abs(years[0] - ref["year"]) <= 1
              and bool(first) and any(w in first.split() for w in surname))
        if (ok, sim) > (best["matched"], best["similarity"]):
            best = {"matched": ok, "similarity": round(sim, 2), "doi": it["DOI"], "title": title,
                    "author": first, "year": years[0], "journal": (it.get("container-title") or [""])[0]}
    time.sleep(0.2)
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--round", type=int, default=2)
    args = ap.parse_args()
    out = ROOT / "eval" / "results"
    cases = [r for r in json.loads((out / f"r{args.round}.json").read_text())
             if r["case"]["category"] in {"factual", "comparison"}]
    llm, http = OpenRouterLLM(load_config()), requests.Session()
    http.headers["User-Agent"] = "BioLit-student-project/0.1"
    rows, missing = [], []
    for r in cases:
        cid, q = r["case"]["id"], r["case"]["question"]
        llm.models = [r["rag"]["model"]]  # the same model on both sides: free models differ a lot in this test
        try:
            res = llm.chat([{"role": "system", "content": PROMPT}, {"role": "user", "content": q}])
        except DailyLimitError as exc:
            print(f"STOPPED at {cid}: {exc} Nothing written; rerun after the reset.")
            return 2
        except LLMError as exc:
            missing.append(cid)
            print(f"{cid}: no answer ({str(exc)[:160]})", flush=True)
            continue
        alone = [{**x, "crossref": lookup(x, http)} for x in parse_refs(res.text)]
        seen, cited = set(), []
        for s in r["rag"]["sources"]:
            if s["pmcid"] not in seen:
                seen.add(s["pmcid"])
                x = {"author": s["authors"].split(",")[0].rsplit(" ", 1)[0], "year": s["year"], "title": s["title"],
                     "journal": s["journal"]}
                cited.append({**x, "crossref": lookup(x, http)})
        rows.append({"id": cid, "question": q, "model": res.model, "biolit_model": r["rag"]["model"],
                     "answer_alone": res.text, "alone": alone, "biolit": cited})
        print(f"{cid}: alone {sum(x['crossref']['matched'] for x in alone)}/{len(alone)}  "
              f"BioLit {sum(x['crossref']['matched'] for x in cited)}/{len(cited)}", flush=True)
    (out / f"references_r{args.round}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))

    def total(key):
        xs = [x["crossref"]["matched"] for r in rows for x in r[key]]
        return f"{sum(xs)} of {len(xs)}" + (f" ({sum(xs) / len(xs):.0%})" if xs else "")

    md = [f"# Do the references exist? (Round {args.round})\n", (__doc__ or "").split("\n\n")[1].replace("\n", " ") + "\n",
          f"- Questions: {len(rows)} of {len(cases)}" + (f" (no answer from the model: {', '.join(missing)})" if missing else ""),
          f"- Same model on both sides of each question: {', '.join(sorted({r['model'] for r in rows}))}\n",
          "| | References that matched a real record |", "|---|---|",
          f"| The AI model alone | {total('alone')} |", f"| The model with BioLit | {total('biolit')} |",
          "\n## Every reference\n", "| Question | Side | Reference as given | Matched | Closest Crossref record |", "|---|---|---|---|---|"]
    for r in rows:
        for side in ("alone", "biolit"):
            for x in r[side]:
                c = x["crossref"]
                md.append(f"| {r['id']} | {side} | {x['author']} ({x['year']}). {x['title']}. *{x['journal']}* | "
                          f"{'yes' if c['matched'] else 'NO'} | {c.get('author', '')} ({c.get('year', '')}). "
                          f"{c.get('title', '')}. doi:{c.get('doi', '-')} |".replace("\n", " "))
    (out / f"references_r{args.round}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nalone {total('alone')} | BioLit {total('biolit')} | unanswered {len(missing)}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
