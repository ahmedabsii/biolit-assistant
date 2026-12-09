#!/usr/bin/env python3
"""Ask BioLit one question from the command line (same pipeline as the web app)."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.answer import answer_question  # noqa: E402
from biolit.config import load_config  # noqa: E402
from biolit.index import Index  # noqa: E402
from biolit.llm import OpenRouterLLM  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("question")
    args = ap.parse_args()
    cfg = load_config()
    a = answer_question(args.question, Index(cfg), OpenRouterLLM(cfg), cfg)
    print(f"status: {a.status}   model: {a.model or '-'}{' (cached)' if a.cached else ''}")
    print()
    print(textwrap.fill(a.text, 100))
    if a.sources:
        print("\nSources:")
        for s in a.sources:
            print(f"  [S{s.n}] {s.reference}\n        {s.url}  (section: {s.section})")
    if a.flags:
        print(f"\nflags: {', '.join(a.flags)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
