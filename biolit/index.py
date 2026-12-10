"""Embeddings (sentence-transformers) + vector store (Chroma, on disk) + top-k retrieval."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from biolit.config import data_path


class Index:
    def __init__(self, cfg: dict, path: Path | None = None):
        self.cfg = cfg["index"]
        self.path = path or data_path("chroma")

    # --- lazy heavy resources -------------------------------------------------
    @cached_property
    def device(self) -> str:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"

    @cached_property
    def model(self):
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self.cfg["embedding_model"], device=self.device)

    @cached_property
    def client(self):
        import chromadb

        return chromadb.PersistentClient(
            path=str(self.path), settings=chromadb.Settings(anonymized_telemetry=False)
        )

    @cached_property
    def collection(self):
        # We always pass our own embeddings, so Chroma's default embedding function is never used.
        return self.client.get_or_create_collection(
            name=self.cfg["collection"],
            metadata={"hnsw:space": "cosine", "embedding_model": self.cfg["embedding_model"]},
            embedding_function=None,
        )

    # --- embeddings -----------------------------------------------------------
    def embed_passages(self, texts: list[str], progress: bool = False) -> list[list[float]]:
        vecs = self.model.encode(
            texts, batch_size=self.cfg["embed_batch_size"], normalize_embeddings=True,
            show_progress_bar=progress, convert_to_numpy=True,
        )
        return vecs.tolist()

    def embed_query(self, query: str) -> list[float]:
        vec = self.model.encode([self.cfg["query_prefix"] + query], normalize_embeddings=True, convert_to_numpy=True)
        return vec[0].tolist()

    # --- store ----------------------------------------------------------------
    def count(self) -> int:
        return self.collection.count()

    def all_ids(self) -> set[str]:
        return set(self.collection.get(include=[])["ids"]) if self.count() else set()

    def stored_hashes(self) -> dict[str, str]:
        if not self.count():
            return {}
        got = self.collection.get(include=["metadatas"])
        return {i: (m or {}).get("text_hash", "") for i, m in zip(got["ids"], got["metadatas"])}

    def delete(self, ids: list[str]) -> None:
        batch = self.client.get_max_batch_size()
        for i in range(0, len(ids), batch):
            self.collection.delete(ids=ids[i:i + batch])

    def upsert(self, chunks: list[dict], progress: bool = True) -> None:
        """Idempotent write: rerunning with the same chunks leaves the count unchanged."""
        batch = min(self.client.get_max_batch_size(), 2048)
        for i in range(0, len(chunks), batch):
            part = chunks[i:i + batch]
            self.collection.upsert(
                ids=[c["id"] for c in part],
                embeddings=self.embed_passages([c["embed_text"] for c in part], progress=progress),
                documents=[c["text"] for c in part],
                metadatas=[c["metadata"] for c in part],
            )
            if progress:
                print(f"  upserted {min(i + batch, len(chunks))}/{len(chunks)} chunks", flush=True)

    def retrieve(self, query: str, k: int | None = None) -> list[dict]:
        """Top-k passages by cosine similarity, with at most `max_chunks_per_paper` from any one paper."""
        k = k or self.cfg["top_k"]
        per_paper = self.cfg.get("max_chunks_per_paper", k)
        pool = max(k, self.cfg.get("candidate_pool", k))
        res = self.collection.query(
            query_embeddings=[self.embed_query(query)], n_results=min(pool, max(self.count(), 1)),
            include=["documents", "metadatas", "distances"],
        )
        picked, per = [], {}
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
            if per.get(meta["pmcid"], 0) >= per_paper:
                continue
            per[meta["pmcid"]] = per.get(meta["pmcid"], 0) + 1
            picked.append({"id": cid, "text": doc, "metadata": meta, "score": round(1.0 - dist, 4)})
            if len(picked) == k:
                break
        return picked
