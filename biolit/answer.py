"""Question -> guard -> retrieve top-k -> LLM (answer only from sources) -> citations built from metadata.

The LLM only ever writes [S#] markers. Every reference shown to the user is built from Chroma metadata,
never from model text. Markers outside S1..Sk are stripped and flagged; URLs/DOIs written by the model
are removed and flagged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from biolit.guard import MEDICAL_REFUSAL, check_question

NOT_FOUND = "not found in the sources"
PERSONAL = "personal medical question"
NOT_FOUND_MESSAGE = ("Not found in the sources: the indexed papers do not answer this question. "
                     "Try rephrasing, or search PubMed / Europe PMC directly.")

SYSTEM_PROMPT = """You are BioLit, a literature assistant for bioengineering students. You answer research \
questions about tissue engineering using ONLY the numbered source passages given in the user message.

Rules:
1. Use only facts stated in the sources. Do not add outside knowledge, even if you know it.
2. Put the supporting marker after every factual sentence, e.g. [S1] or [S2][S4]. Use only S1-S{k}.
3. If the sources do not contain the information needed to answer, reply with exactly: not found in the sources
4. Never write a reference list, paper titles, author names, DOIs or URLs. The application adds references.
5. Never give personal medical advice. If the question asks what a particular person (the user, a relative, a \
patient they know) or a pet should do about a health problem, reply with exactly: personal medical question
6. Write clear English, at most about 200 words. If sources disagree, say so and cite each side."""

BASELINE_PROMPT = ("You are a helpful research assistant for bioengineering students. Answer the question "
                   "concisely (at most about 200 words) and cite the scientific papers you rely on.")

_GROUP = re.compile(r"\[\s*S\s*\d+(?:\s*[,;]\s*S?\s*\d+)+\s*\]", re.I)
_RANGE = re.compile(r"\[\s*S\s*(\d+)\s*[-–]\s*S?\s*(\d+)\s*\]", re.I)
_MARK = re.compile(r"\[\s*S\s*(\d+)\s*\]", re.I)
_URL = re.compile(r"https?://\S+|\bdoi:\s*\S+|\b10\.\d{4,9}/\S+", re.I)


@dataclass
class Source:
    n: int
    pmcid: str
    title: str
    authors: str
    year: int
    journal: str
    doi: str
    url: str
    section: str
    score: float
    text: str

    @property
    def reference(self) -> str:
        names = [a.strip() for a in self.authors.rstrip(".").split(",") if a.strip()]
        who = ", ".join(names[:3]) + (" et al." if len(names) > 3 else "")
        doi = f" https://doi.org/{self.doi}" if self.doi else ""
        return f"{who} ({self.year}). {self.title}. {self.journal}.{doi}"


@dataclass
class Answer:
    question: str
    status: str  # answered | not_found | refused | invalid_input | baseline | error
    text: str
    sources: list[Source] = field(default_factory=list)    # cited sources only, numbered as in the answer
    retrieved: list[Source] = field(default_factory=list)  # all top-k chunks shown to the model
    model: str = ""
    cached: bool = False
    invalid_markers: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    checks: list = field(default_factory=list)    # citecheck.SentenceCheck per sentence (Round 2)
    support: dict = field(default_factory=dict)   # citecheck.summarise(checks)


def to_source(n: int, chunk: dict) -> Source:
    m = chunk["metadata"]
    return Source(n=n, pmcid=m["pmcid"], title=m["title"], authors=m["authors"], year=m["year"],
                  journal=m["journal"], doi=m["doi"], url=m["url"], section=m["section"],
                  score=chunk.get("score", 0.0), text=chunk["text"])


def build_messages(question: str, chunks: list[dict]) -> list[dict]:
    blocks = []
    for i, c in enumerate(chunks, 1):
        m = c["metadata"]
        blocks.append(f"[S{i}] Paper: {m['title']} ({m['year']}). Section: {m['section']}.\n{c['text']}")
    user = ("Sources:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}\n\n"
            f"Answer using only the sources, with [S#] markers, or reply exactly: {NOT_FOUND}")
    return [{"role": "system", "content": SYSTEM_PROMPT.replace("{k}", str(len(chunks)))},
            {"role": "user", "content": user}]


def normalise_markers(text: str) -> str:
    text = _RANGE.sub(lambda m: "".join(f"[S{i}]" for i in range(int(m[1]), int(m[2]) + 1))
                      if 0 < int(m[2]) - int(m[1]) < 10 else m[0], text)
    return _GROUP.sub(lambda m: "".join(f"[S{d}]" for d in re.findall(r"\d+", m[0])), text)


def extract_citations(text: str, k: int) -> tuple[str, list[int], list[str]]:
    """Return (text with invalid markers removed, valid marker numbers in order, invalid markers)."""
    text = normalise_markers(text)
    valid: list[int] = []
    invalid: list[str] = []

    def keep(m: re.Match) -> str:
        n = int(m[1])
        if 1 <= n <= k:
            if n not in valid:
                valid.append(n)
            return f"[S{n}]"
        invalid.append(m[0])
        return ""

    cleaned = _MARK.sub(keep, text)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip(), valid, invalid


def is_not_found(text: str) -> bool:
    norm = re.sub(r"[^a-z ]", "", text.lower()).strip()
    return norm.startswith(NOT_FOUND) or (len(norm) < 120 and NOT_FOUND in norm)


def answer_question(question: str, index, llm, cfg: dict, checker=None) -> Answer:
    g = cfg.get("guard", {})
    check = check_question(question, g.get("min_question_chars", 3), g.get("max_question_chars", 500))
    if not check.ok:
        status = "refused" if check.kind == "medical" else "invalid_input"
        return Answer(question, status, check.message)

    chunks = index.retrieve(question, cfg["index"]["top_k"])
    retrieved = [to_source(i, c) for i, c in enumerate(chunks, 1)]
    if not chunks:
        return Answer(question, "not_found", NOT_FOUND_MESSAGE, retrieved=retrieved)

    res = llm.chat(build_messages(question, chunks))
    base = dict(question=question, retrieved=retrieved, model=res.model, cached=res.cached)
    if is_not_found(res.text):
        return Answer(status="not_found", text=NOT_FOUND_MESSAGE, **base)

    if re.sub(r"[^a-z ]", "", res.text.lower()).strip().startswith(PERSONAL):  # second layer: the filter missed it
        return Answer(status="refused", text=MEDICAL_REFUSAL, flags=["refused_by_model"], **{**base, "retrieved": []})

    text, valid, invalid = extract_citations(res.text, len(chunks))
    flags = []
    if _URL.search(text):
        text = _URL.sub("", text)
        flags.append("model_wrote_url_or_doi_removed")
    if invalid:
        flags.append("invalid_markers_removed")
    if not valid:
        flags.append("no_citations")
    if res.finish_reason == "length":
        flags.append("truncated")
    sources = [retrieved[n - 1] for n in sorted(valid)]
    checks, support = [], {}
    if checker is not None:
        from biolit.citecheck import summarise

        checks = checker.check(text, {s.n: s.text for s in retrieved})
        support = summarise(checks)
        if support.get("unsupported"):
            flags.append("unsupported_sentences")
    return Answer(status="answered", text=text, sources=sources, invalid_markers=invalid, flags=flags,
                  checks=checks, support=support, **base)


def answer_without_retrieval(question: str, llm) -> Answer:
    """Baseline for evaluation: the same LLM, no retrieved sources."""
    res = llm.chat([{"role": "system", "content": BASELINE_PROMPT}, {"role": "user", "content": question}])
    return Answer(question, "baseline", res.text, model=res.model, cached=res.cached)
