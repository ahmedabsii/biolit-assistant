"""Automatic citation check (Round 2): does each cited passage support its sentence?

Zero LLM calls. For every sentence of an answer:
  score = 0.5 * cosine(sentence, best cited passage)  [bge-small, already loaded for retrieval]
        + 0.5 * share of the sentence's content words found in the cited passages
  supported >= 0.60 > weak >= 0.45 > unsupported
Numbers in the sentence (e.g. "67.6%", "28 days") that do not occur in the cited passages are flagged.
A factual sentence with no [S#] marker is "uncited".

Calibrated on Round 1 answers: correct citations 100% kept, randomly swapped citations 93% rejected at 0.60.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")
_MARK = re.compile(r"\[S(\d+)\]")
_NUM = re.compile(r"(?<![A-Za-z])\d+(?:[.,]\d+)?")
_STOP = set("which with that this from have been were their they these those also into such than more most other about "
            "between while where when what both each only some very used using based can may however therefore".split())


def content_words(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z][a-z0-9\-]{3,}", text.lower()) if w not in _STOP}


def numbers(text: str) -> set[str]:
    return {n.replace(",", ".") for n in _NUM.findall(text)}


@dataclass
class SentenceCheck:
    text: str
    cites: list[int]
    status: str  # supported | weak | unsupported | uncited | not_factual
    score: float | None = None
    missing_numbers: list[str] = field(default_factory=list)


def split_sentences(answer: str) -> list[str]:
    parts = []
    for block in re.split(r"\n+", answer):
        block = block.strip().lstrip("-*• ").strip()
        if block:
            parts += [s.strip() for s in _SPLIT.split(block) if s.strip()]
    return parts


class CitationChecker:
    def __init__(self, embed, supported: float = 0.60, weak: float = 0.45, min_words: int = 5):
        """`embed(list[str]) -> list[list[float]]` returns normalised vectors (Index.embed_passages)."""
        self.embed = embed
        self.supported, self.weak, self.min_words = supported, weak, min_words

    def check(self, answer: str, passages: dict[int, str]) -> list[SentenceCheck]:
        out: list[SentenceCheck] = []
        for sent in split_sentences(answer):
            cites = [int(n) for n in _MARK.findall(sent) if int(n) in passages]
            clean = _MARK.sub("", sent).strip()
            if len(clean.split()) < self.min_words or clean.endswith(":"):
                out.append(SentenceCheck(clean, cites, "not_factual"))
                continue
            if not cites:
                out.append(SentenceCheck(clean, [], "uncited"))
                continue
            ctx = [passages[c] for c in dict.fromkeys(cites)]
            vecs = self.embed([clean] + ctx)
            sim = max(sum(a * b for a, b in zip(vecs[0], v)) for v in vecs[1:])
            words = content_words(clean)
            cover = len(words & content_words(" ".join(ctx))) / len(words) if words else 0.0
            score = round(0.5 * sim + 0.5 * cover, 3)
            ctx_nums = numbers(" ".join(ctx))
            missing = sorted(n for n in numbers(clean) if n not in ctx_nums)
            status = "supported" if score >= self.supported else "weak" if score >= self.weak else "unsupported"
            if missing and status == "supported":
                status = "weak"
            out.append(SentenceCheck(clean, cites, status, score, missing))
        return out


def summarise(checks: list[SentenceCheck]) -> dict:
    factual = [c for c in checks if c.status != "not_factual"]
    n = len(factual)
    count = {s: sum(c.status == s for c in factual) for s in ("supported", "weak", "unsupported", "uncited")}
    return {"sentences": n, **count, "support_rate": round(count["supported"] / n, 3) if n else None}
