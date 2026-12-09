"""Chunking: windows with overlap, never across sections, complete scalar metadata, stable ids."""

from biolit.chunking import chunk_paper, split_words

PAPER = {
    "pmcid": "PMC1", "title": "A paper", "year": 2020, "journal": "J", "authors": "A B, C D.", "doi": "10.1/x",
    "url": "https://europepmc.org/article/PMC/PMC1", "license": "cc by", "cited_by": 3,
    "abstract": "short abstract " * 20,
    "sections": [
        {"title": "Introduction", "text": " ".join(f"intro{i}" for i in range(700))},
        {"title": "Tiny", "text": "too short"},
        {"title": "Results", "text": " ".join(f"res{i}" for i in range(120))},
    ],
}


def test_split_words_overlap_and_tail_merge():
    words = [str(i) for i in range(700)]
    spans = split_words(words, 300, 50)
    assert spans[0] == (0, 300)
    assert spans[1][0] == 250  # 50-word overlap
    assert spans[-1][1] == 700  # everything covered
    assert all(e - s <= 360 for s, e in spans)  # tail merge never exceeds 1.2x


def test_chunks_never_cross_sections():
    chunks = chunk_paper(PAPER, 300, 50, 15)
    for c in chunks:
        words = c["text"].split()
        prefixes = {w.rstrip("0123456789") for w in words}
        assert len(prefixes) == 1 or c["metadata"]["section"] == "Abstract"
    assert {c["metadata"]["section"] for c in chunks} == {"Abstract", "Introduction", "Results"}


def test_metadata_complete_scalar_and_ids_unique():
    chunks = chunk_paper(PAPER, 300, 50, 15)
    ids = [c["id"] for c in chunks]
    assert len(ids) == len(set(ids)) and ids[0] == "PMC1#000"
    for c in chunks:
        m = c["metadata"]
        for key in ("pmcid", "title", "section", "year", "journal", "authors", "doi", "url", "license", "chunk_index"):
            assert key in m and isinstance(m[key], (str, int, float, bool))
        assert c["embed_text"].startswith("A paper. ")


def test_rechunking_is_deterministic():
    assert chunk_paper(PAPER) == chunk_paper(PAPER)
