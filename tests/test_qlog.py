"""Query log: no identity, and refused medical question text is never stored."""

import json

from biolit.answer import Answer, Source
from biolit.qlog import log_query

SRC = Source(1, "PMC1", "T", "A B", 2020, "J", "10.1/x", "u", "Results", 0.9, "text")


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_query_log_has_no_identity(tmp_path):
    a = Answer("Which scaffolds work?", "answered", "Scaffold [S1].", sources=[SRC], retrieved=[SRC], model="m")
    log_query(a, "sess123", "ans1", 1.234, log_dir=tmp_path)
    [row] = read(tmp_path / "queries.jsonl")
    assert row["question"] == "Which scaffolds work?" and row["cited"] == ["PMC1"] and row["latency_s"] == 1.23
    assert set(row) == {"ts", "session", "answer_id", "status", "question", "model", "cached", "retrieved",
                        "cited", "support", "flags", "latency_s"}


def test_refused_medical_question_text_not_stored(tmp_path):
    a = Answer("I have knee pain, which implant should I get?", "refused", "refusal")
    log_query(a, "s", "a", 0.0, log_dir=tmp_path)
    [row] = read(tmp_path / "queries.jsonl")
    assert row["question"] is None and row["status"] == "refused"
