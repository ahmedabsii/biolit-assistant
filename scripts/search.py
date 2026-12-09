#!/usr/bin/env python3
"""Retrieval only, no LLM: print the top-k chunks for a question with their citation metadata."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.config import load_config  # noqa: E402
from biolit.index import Index  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=None)
    args = ap.parse_args()
    cfg = load_config()
    hits = Index(cfg).retrieve(args.question, args.k)
    for i, h in enumerate(hits, 1):
        m = h["metadata"]
        print(f"[S{i}] score {h['score']:.3f}  {m['pmcid']}  {m['title']} ({m['year']})")
        print(f"     section: {m['section']}  ·  {m['url']}")
        print(textwrap.indent(textwrap.fill(h["text"][:400] + "…", 100), "     "))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
