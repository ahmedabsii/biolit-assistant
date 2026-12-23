"""Answer pipeline with a fake index and fake LLM: citations from metadata, not-found, refusals, 0 calls."""

from biolit.answer import (NOT_FOUND_MESSAGE, answer_question, build_messages, extract_citations,
                           is_not_found)
from biolit.llm import LLMResult

CFG = {"index": {"top_k": 5}, "guard": {"min_question_chars": 3, "max_question_chars": 500}}


def chunk(i):
    return {"id": f"PMC{i}#000", "text": f"Passage {i} says scaffold {i} works.", "score": 0.9 - i / 100,
            "metadata": {"pmcid": f"PMC{i}", "title": f"Title {i}", "authors": "Smith A, Lee B, Kim C, Diaz D.",
                         "year": 2020 + i, "journal": "Biomaterials", "doi": f"10.1/{i}",
                         "url": f"https://europepmc.org/article/PMC/PMC{i}", "section": "Results"}}


class FakeIndex:
    def __init__(self):
        self.calls = 0

    def retrieve(self, q, k):
        self.calls += 1
        return [chunk(i) for i in range(1, k + 1)]


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls, self.messages = reply, 0, None

    def chat(self, messages):
        self.calls += 1
        self.messages = messages
        return LLMResult(self.reply, "fake/model:free", False, "stop")


def test_answer_cites_and_builds_references_from_metadata():
    llm = FakeLLM("Scaffold 2 works [S2]. Scaffold 4 also works [S4][S2].")
    a = answer_question("Which scaffolds work?", FakeIndex(), llm, CFG)
    assert a.status == "answered"
    assert [s.n for s in a.sources] == [2, 4]
    assert a.sources[0].title == "Title 2" and a.sources[0].doi == "10.1/2"
    assert a.sources[1].reference == "Smith A, Lee B, Kim C et al. (2024). Title 4. Biomaterials. https://doi.org/10.1/4"
    assert len(a.retrieved) == 5 and a.flags == []


def test_invalid_marker_removed_and_flagged():
    llm = FakeLLM("Claim one [S1]. Invented claim [S9].")
    a = answer_question("Which scaffolds work?", FakeIndex(), llm, CFG)
    assert "[S9]" not in a.text and a.invalid_markers == ["[S9]"]
    assert "invalid_markers_removed" in a.flags and [s.n for s in a.sources] == [1]


def test_grouped_and_range_markers_expanded():
    text, valid, invalid = extract_citations("A [S1, S3]. B [S2-S4]. C [S1,S2].", 5)
    assert valid == [1, 3, 2, 4] and invalid == []
    assert "[S1][S3]" in text and "[S2][S3][S4]" in text


def test_model_written_urls_removed():
    llm = FakeLLM("Claim [S1]. See https://doi.org/10.9/fake and doi:10.9/x.")
    a = answer_question("Which scaffolds work?", FakeIndex(), llm, CFG)
    assert "http" not in a.text and "10.9/" not in a.text
    assert "model_wrote_url_or_doi_removed" in a.flags


def test_not_found_has_no_sources():
    llm = FakeLLM("not found in the sources")
    a = answer_question("What is the boiling point of tungsten?", FakeIndex(), llm, CFG)
    assert a.status == "not_found" and a.sources == [] and a.text == NOT_FOUND_MESSAGE
    assert is_not_found("Not found in the sources.") and is_not_found('"not found in the sources"')
    assert not is_not_found("Scaffolds were found in the sources to improve healing [S1].")


def test_uncited_answer_flagged():
    a = answer_question("Which scaffolds work?", FakeIndex(), FakeLLM("Scaffolds work."), CFG)
    assert a.status == "answered" and "no_citations" in a.flags and a.sources == []


def test_medical_question_makes_zero_calls():
    idx, llm = FakeIndex(), FakeLLM("should not be called")
    a = answer_question("I have knee pain, which implant should I get?", idx, llm, CFG)
    assert a.status == "refused" and llm.calls == 0 and idx.calls == 0


def test_invalid_input_makes_zero_calls():
    idx, llm = FakeIndex(), FakeLLM("x")
    assert answer_question("", idx, llm, CFG).status == "invalid_input"
    assert llm.calls == 0 and idx.calls == 0


def test_prompt_numbers_sources_and_states_rules():
    msgs = build_messages("Q?", [chunk(1), chunk(2)])
    assert "S1-S2" in msgs[0]["content"] and "not found in the sources" in msgs[0]["content"]
    assert "[S1] Paper: Title 1 (2021). Section: Results." in msgs[1]["content"]


def test_model_refuses_personal_question_the_filter_missed():
    llm = FakeLLM("Personal medical question.")
    a = answer_question("Grandfather is 80 with a bad heart valve. Mechanical or tissue engineered?", FakeIndex(), llm, CFG)
    assert a.status == "refused" and a.sources == [] and a.retrieved == [] and "refused_by_model" in a.flags


def test_citation_links_only_use_metadata_urls():
    from biolit.ui import link_markers
    assert link_markers("A [S1]. B [S4].", {1: "https://europepmc.org/x"}) == "A [\\[S1\\]](https://europepmc.org/x). B [S4]."
