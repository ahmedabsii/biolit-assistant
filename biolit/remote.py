"""Online deployment: download the prebuilt search index from a Hugging Face dataset on first start.

The index is downloaded into a staging folder and moved into place only when complete; a marker file written
last says it is ready. The app never opens data/chroma before that marker exists, so concurrent first visits
cannot open (and create an empty database in) a half-downloaded folder.
"""

from __future__ import annotations

import os
import shutil

from biolit.config import DATA_DIR, ensure_dir

INDEX_REPO = os.environ.get("BIOLIT_INDEX_REPO", "shawqi0/biolit-index-r2")
FILES = ["chroma", "manifest.json", "llm_cache.jsonl"]
MARKER = DATA_DIR / ".index_ready_r2"


def ensure_index() -> None:
    if MARKER.exists():
        return
    from huggingface_hub import snapshot_download  # installed with sentence-transformers

    staging = ensure_dir(DATA_DIR / ".download")
    snapshot_download(repo_id=INDEX_REPO, repo_type="dataset", local_dir=str(staging),
                      allow_patterns=["chroma/*", "chroma/**", "manifest.json", "llm_cache.jsonl"])
    for name in FILES:
        src, dst = staging / name, DATA_DIR / name
        if not src.exists():
            raise RuntimeError(f"Index download incomplete: {name} missing from {INDEX_REPO}")
        if dst.is_dir():
            shutil.rmtree(dst)  # a partial or empty index left by an earlier failed start
        elif dst.exists():
            dst.unlink()
        src.rename(dst)
    MARKER.write_text(INDEX_REPO)
    shutil.rmtree(staging, ignore_errors=True)
