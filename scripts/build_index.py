#!/usr/bin/env python3
"""Phase 5: chunk data/papers.jsonl, embed with bge-small and upsert into Chroma (data/chroma).

Idempotent: rerunning leaves the chunk count unchanged; chunks of papers no longer in the corpus are deleted.
Writes data/reports/index_report.json.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from biolit.chunking import chunk_paper  # noqa: E402
from biolit.config import data_path, ensure_dir, load_config  # noqa: E402
from biolit.index import Index  # noqa: E402


def main() -> int:
    cfg = load_config()
    ic = cfg["index"]
    papers = [json.loads(line) for line in open(data_path("papers.jsonl"), encoding="utf-8") if line.strip()]
    chunks = [c for p in papers for c in chunk_paper(p, ic["chunk_words"], ic["overlap_words"], ic["min_chunk_words"])]
    print(f"{len(papers)} papers -> {len(chunks)} chunks", flush=True)

    start = time.monotonic()
    idx = Index(cfg)
    stored = idx.stored_hashes()
    stale = sorted(set(stored) - {c["id"] for c in chunks})
    if stale:
        print(f"deleting {len(stale)} stale chunks", flush=True)
        idx.delete(stale)
    todo = [c for c in chunks if stored.get(c["id"]) != c["metadata"]["text_hash"]]
    print(f"{len(chunks) - len(todo)} chunks unchanged; embedding {len(todo)} with {ic['embedding_model']} "
          f"on {idx.device}", flush=True)
    if todo:
        idx.upsert(todo)
    secs = round(time.monotonic() - start, 1)

    words = [len(c["text"].split()) for c in chunks]
    report = {
        "papers": len(papers),
        "chunks": len(chunks),
        "collection_count": idx.count(),
        "embedding_model": ic["embedding_model"],
        "device": idx.device,
        "chunk_words": {"min": min(words), "median": int(statistics.median(words)), "max": max(words)},
        "seconds": secs,
    }
    (ensure_dir(data_path("reports")) / "index_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    ok = report["collection_count"] == len(chunks)
    print("INDEX OK" if ok else "INDEX COUNT MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
