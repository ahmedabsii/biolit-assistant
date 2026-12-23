"""Saved questions: an answer survives the trip to the browser and back; damaged or foreign entries are ignored."""

import json

from biolit.answer import Answer, Source
from biolit.citecheck import SentenceCheck
from biolit.saved import as_text, from_entry, to_entry

SRC = Source(1, "PMC1", "Title", "Smith A.", 2020, "J", "10.1/1", "https://europepmc.org/1", "Results", 0.9, "Text")


def answer():
    return Answer("Q?", "answered", "Works [S1].", sources=[SRC], retrieved=[SRC], model="m",
                  checks=[SentenceCheck("Works.", [1], "supported", 0.9)], support={"sentences": 1})


def test_round_trip_keeps_the_answer():
    raw = json.dumps({**to_entry(answer(), "abc123"), "saved": 1})
    assert from_entry(raw) == ("Q?", answer(), "abc123")


def test_damaged_or_foreign_entries_are_ignored():
    good = to_entry(answer(), "abc123")
    bad_url = json.loads(json.dumps(good))
    bad_url["answer"]["sources"][0]["url"] = "javascript:alert(1)"
    refused = json.loads(json.dumps(good))
    refused["answer"]["status"] = "refused"
    for raw in ["", "nope", "[]", "{}", json.dumps({**good, "id": "<b>"}), json.dumps(bad_url), json.dumps(refused),
                json.dumps({"id": "a", "answer": {"text": "x"}}), "x" * 300_000]:
        assert from_entry(raw) is None


def test_download_has_question_answer_and_full_reference():
    a = answer()
    a.support = {"sentences": 1, "supported": 1}
    text = as_text(a)
    assert "Q?" in text and "Works [S1]." in text and "[S1] Smith A (2020). Title. J. https://doi.org/10.1/1" in text
    assert "1 of 1 sentences" in text and "Not medical advice" in text
