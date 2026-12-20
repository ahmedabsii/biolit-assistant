"""Online deployment: download the prebuilt search index from a Hugging Face dataset on first start."""

from __future__ import annotations

import os

from biolit.config import DATA_DIR, ensure_dir

INDEX_REPO = os.environ.get("BIOLIT_INDEX_REPO", "shawqi0/biolit-index")
_READY = DATA_DIR / ".index_ready"


def ensure_index() -> None:
    """Download chroma/, manifest.json and the answer cache unless a complete copy is already here."""
    if _READY.exists():
        return
    from huggingface_hub import snapshot_download  # installed with sentence-transformers

    ensure_dir(DATA_DIR)
    snapshot_download(repo_id=INDEX_REPO, repo_type="dataset", local_dir=str(DATA_DIR),
                      allow_patterns=["chroma/*", "chroma/**", "manifest.json", "llm_cache.jsonl"])
    _READY.write_text(INDEX_REPO)
