"""Section-aware chunking: chunks never cross a section boundary and carry citation metadata."""

from __future__ import annotations

import hashlib


def _meta(paper: dict, section: str, index: int) -> dict:
    # Chroma metadata values must be scalar (str/int/float/bool), never None or lists.
    return {
        "pmcid": paper["pmcid"],
        "title": paper.get("title") or "",
        "section": section[:200],
        "year": int(paper.get("year") or 0),
        "journal": paper.get("journal") or "",
        "authors": (paper.get("authors") or "")[:400],
        "doi": paper.get("doi") or "",
        "url": paper.get("url") or "",
        "license": paper.get("license") or "",
        "cited_by": int(paper.get("cited_by") or 0),
        "chunk_index": index,
    }


def split_words(words: list[str], size: int, overlap: int) -> list[tuple[int, int]]:
    """Sliding windows of `size` words with `overlap`; a short tail is merged into the last window."""
    if not words:
        return []
    if size <= overlap:
        raise ValueError("chunk size must be larger than overlap")
    spans, start, n = [], 0, len(words)
    while True:
        end = min(start + size, n)
        if n - end < max(size // 5, 1):  # tail under 20% of a chunk: absorb it
            end = n
        spans.append((start, end))
        if end >= n:
            return spans
        start = end - overlap


def chunk_paper(paper: dict, chunk_words: int = 300, overlap_words: int = 50, min_words: int = 15) -> list[dict]:
    units: list[tuple[str, str]] = []
    if paper.get("abstract"):
        units.append(("Abstract", paper["abstract"]))
    units += [(s["title"], s["text"]) for s in paper.get("sections", [])]

    chunks: list[dict] = []
    for section, text in units:
        words = text.split()
        if len(words) < min_words:
            continue
        for start, end in split_words(words, chunk_words, overlap_words):
            body = " ".join(words[start:end])
            i = len(chunks)
            # the embedding sees title + section too, so a chunk can be found by its paper's topic
            embed_text = f"{paper.get('title', '')}. {section}. {body}"
            meta = _meta(paper, section, i)
            meta["text_hash"] = hashlib.sha1(embed_text.encode("utf-8")).hexdigest()[:16]
            chunks.append({"id": f"{paper['pmcid']}#{i:03d}", "text": body, "embed_text": embed_text,
                           "metadata": meta})
    return chunks
