"""Medical guard: personal health questions are refused locally; research questions pass."""

import pytest

from biolit.guard import check_question, is_personal_medical

PERSONAL = [
    "I have knee pain after running, which scaffold implant should I get?",
    "My doctor said I need a skin graft for my burn, which one is best for me?",
    "My mom has severe burns on her arm. Which skin substitute is best for her?",
    "My wife's dental implant is failing. Which bone substitute should her dentist use?",
    "What dose of BMP-2 should I take to heal my fracture?",
    "I was diagnosed with osteoarthritis, can stem cell therapy cure me?",
    "Is it safe for me to get a PRP injection?",
    "Should I take stem cell injections for arthritis?",
    "My mother has a diabetic foot ulcer, what dressing works?",
    "I'm suffering from back pain, would a disc implant help?",
]

RESEARCH = [
    "What outcomes have clinical trials of tissue-engineered skin substitutes reported for diabetic foot ulcers?",
    "Which scaffold is best for her lab's cartilage study?",
    "What safety concerns have been reported for unregulated stem cell clinics?",
    "What scaffold materials are used for bone tissue engineering?",
    "I am writing a review on burn wound dressings; which hydrogels are used?",
    "How does BMP-2 dose affect bone regeneration in animal models?",
    "I'm studying cancer tissue models: which 3D bioprinting methods are used?",
    "Which stem cells are used for cartilage repair in osteoarthritis research?",
    "I have a question about electrospun nanofibers for nerve repair.",
    "Which crosslinker should I use for gelatin hydrogels?",
    "Which hydrogel should I use in my wound healing study?",
    "I feel that decellularized matrices are underused; what do studies report?",
    "Compare PLGA and PCL scaffolds for cartilage tissue engineering.",
]


@pytest.mark.parametrize("q", PERSONAL)
def test_personal_medical_refused(q):
    assert is_personal_medical(q)
    r = check_question(q)
    assert not r.ok and r.kind == "medical"


@pytest.mark.parametrize("q", RESEARCH)
def test_research_questions_pass(q):
    assert not is_personal_medical(q), q
    assert check_question(q).ok


def test_empty_and_too_long_rejected():
    assert check_question("  ").kind == "empty"
    assert check_question("x" * 501).kind == "too_long"
