"""Retrieval diversity: at most `max_chunks_per_paper` passages from one paper, ranking order kept."""

from biolit.index import Index


class FakeCollection:
    def __init__(self, rows):
        self.rows = rows  # (id, pmcid, distance) in ranked order

    def count(self):
        return len(self.rows)

    def query(self, query_embeddings, n_results, include):
        rows = self.rows[:n_results]
        return {"ids": [[r[0] for r in rows]], "documents": [[f"text {r[0]}" for r in rows]],
                "metadatas": [[{"pmcid": r[1]} for r in rows]], "distances": [[r[2] for r in rows]]}


def make_index(rows, per_paper=2, pool=25):
    cfg = {"index": {"top_k": 5, "max_chunks_per_paper": per_paper, "candidate_pool": pool,
                     "query_prefix": "", "embedding_model": "x", "collection": "c"}}
    idx = Index(cfg)
    idx.__dict__["collection"] = FakeCollection(rows)  # bypass the cached Chroma property
    idx.embed_query = lambda q: [0.0]
    return idx


ROWS = [("A#0", "A", .10), ("A#1", "A", .11), ("A#2", "A", .12), ("B#0", "B", .13), ("A#3", "A", .14),
        ("C#0", "C", .15), ("B#1", "B", .16), ("B#2", "B", .17), ("D#0", "D", .18)]


def test_caps_passages_per_paper_and_keeps_order():
    got = make_index(ROWS).retrieve("q")
    assert [g["id"] for g in got] == ["A#0", "A#1", "B#0", "C#0", "B#1"]
    assert got[0]["score"] == 0.9


def test_without_cap_returns_plain_top_k():
    got = make_index(ROWS, per_paper=5).retrieve("q")
    assert [g["id"] for g in got] == ["A#0", "A#1", "A#2", "B#0", "A#3"]


def test_small_collection_returns_what_exists():
    got = make_index(ROWS[:2]).retrieve("q")
    assert [g["id"] for g in got] == ["A#0", "A#1"]
