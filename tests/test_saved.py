"""Saved questions: an answer survives the trip to the browser and back; damaged or foreign entries are ignored."""

import json

from biolit.answer import Answer, Source
from biolit.citecheck import SentenceCheck
from biolit.saved import as_text, from_entry, to_entry

SRC = Source(1, "PMC1", "Title", "Smith A.", 2020, "J", "10.1/1", "https://europepmc.org/1", "Results", 0.9, "Text")


def answer(question="Q?"):
    return Answer(question, "answered", "Works [S1].", sources=[SRC], retrieved=[SRC], model="m",
                  checks=[SentenceCheck("Works.", [1], "supported", 0.9)], support={"sentences": 1})


def test_whole_conversation_comes_back_in_order():
    history = [(f"Q{i}", answer(f"Q{i}"), f"id{i}") for i in range(5)]
    cid, items = from_entry(json.dumps({**to_entry("conv1", history), "saved": 1}))
    assert cid == "conv1" and [i[0] for i in items] == ["Q0", "Q1", "Q2", "Q3", "Q4"]
    assert [i[2] for i in items] == [h[2] for h in history]
    a = items[3][1]
    assert a.text == "Works [S1]." and a.checks == answer().checks and a.sources[0].reference == SRC.reference
    assert a.retrieved[0].text == "Text"


def test_declined_questions_and_errors_are_left_out():
    history = [("Q0", answer("Q0"), "id0"), ("My knee?", Answer("My knee?", "refused", "No"), "id1"),
               ("Q2", Answer("Q2", "error", "Busy"), "id2"), ("Q3", answer("Q3"), "id3")]
    entry = to_entry("conv1", history)
    assert [i["question"] for i in entry["items"]] == ["Q0", "Q3"] and "knee" not in json.dumps(entry)
    assert to_entry("conv1", history[1:3]) is None


def test_damaged_or_foreign_entries_are_ignored():
    good = to_entry("conv1", [("Q?", answer(), "abc123")])
    assert from_entry(json.dumps(good))

    def changed(edit):
        e = json.loads(json.dumps(good))
        edit(e)
        return json.dumps(e)

    for raw in ["", "nope", "[]", "{}", "x" * 3_000_000, json.dumps({**good, "id": "<b>"}), json.dumps({**good, "items": []}),
                changed(lambda e: e["items"][0]["answer"]["sources"][0].update(url="javascript:alert(1)")),
                changed(lambda e: e["items"][0]["answer"].update(status="refused")),
                changed(lambda e: e["items"][0].update(answer={"text": "x"})),
                changed(lambda e: e["items"].append(e["items"][0]))]:
        assert from_entry(raw) is None


def test_download_has_question_answer_and_full_reference():
    a = answer()
    a.support = {"sentences": 1, "supported": 1}
    text = as_text(a)
    assert "Q?" in text and "Works [S1]." in text and "[S1] Smith A (2020). Title. J. https://doi.org/10.1/1" in text
    assert "1 of 1 sentences" in text and "Not medical advice" in text
