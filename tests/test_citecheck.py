"""Citation check with a deterministic bag-of-words embedder (no model download needed)."""

import math
import re

from biolit.answer import answer_question
from biolit.citecheck import CitationChecker, split_sentences, summarise
from tests.test_answer import CFG, FakeIndex, FakeLLM


def bow_embed(texts):
    vocab = sorted({w for t in texts for w in re.findall(r"[a-z]+", t.lower())})
    out = []
    for t in texts:
        words = re.findall(r"[a-z]+", t.lower())
        v = [words.count(w) for w in vocab]
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / n for x in v])
    return out


PASSAGES = {
    1: "Electrospun cells showed a viability of 67.6 percent compared with 70.6 percent for controls cultured in dishes.",
    2: "Chitosan is a cationic polysaccharide derived from chitin with antibacterial properties.",
}
checker = CitationChecker(bow_embed)


def test_supported_sentence():
    [c] = checker.check("Electrospun cells showed a viability of 67.6 percent compared with controls [S1].", PASSAGES)
    assert c.status == "supported" and c.cites == [1] and c.missing_numbers == []


def test_wrong_citation_is_unsupported():
    [c] = checker.check("Electrospun cells showed a viability of 67.6 percent compared with controls [S2].", PASSAGES)
    assert c.status == "unsupported"


def test_number_not_in_source_downgrades():
    [c] = checker.check("Electrospun cells showed a viability of 95 percent compared with controls [S1].", PASSAGES)
    assert c.missing_numbers == ["95"] and c.status != "supported"


def test_uncited_and_short_sentences():
    checks = checker.check("Summary:\nChitosan comes from chitin and kills bacteria well.", PASSAGES)
    assert [c.status for c in checks] == ["not_factual", "uncited"]


def test_summary_and_sentence_split():
    assert split_sentences("A b c d e [S1]. F g h i j [S2].\n- Item one two three four") == \
        ["A b c d e [S1].", "F g h i j [S2].", "Item one two three four"]
    s = summarise(checker.check("Chitosan is a cationic polysaccharide derived from chitin [S2]. "
                                "Chitosan is a cationic polysaccharide derived from chitin [S1].", PASSAGES))
    assert s["sentences"] == 2 and s["supported"] == 1 and s["support_rate"] == 0.5


def test_pipeline_attaches_checks_and_flags():
    llm = FakeLLM("Passage 2 says scaffold 2 works [S2]. Completely unrelated cooking recipe sentence here [S3].")
    a = answer_question("Which scaffolds work?", FakeIndex(), llm, CFG, checker=checker)
    assert [c.status for c in a.checks] == ["supported", "unsupported"]
    assert a.support["support_rate"] == 0.5 and "unsupported_sentences" in a.flags
