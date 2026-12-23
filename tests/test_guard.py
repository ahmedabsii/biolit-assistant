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
    "My grandma broke her hip, which implant would be best?",
    "I'm 45 and my knee cartilage is worn out. What are my options?",
    "Can stem cells fix my back?",
    "Our daughter has a burn scar. Would a skin graft work for her?",
    "I had ACL surgery last month, can a scaffold speed up my recovery?",
    "My uncle has kidney failure, can he get a bioprinted kidney?",
    "I keep getting gum infections, would a bone graft help me?",
    "My dog has arthritis, should I give him stem cells?",
    "Doctor says I need a bone graft. Autograft or synthetic?",
    "Is it safe to get stem cell injections while pregnant?",
    "I am a patient with osteoporosis, which scaffold suits me?",
    "My cousin lost a finger. Can it be regrown?",
    "should i get a hydrogel injection for knee pain",
    "We want to know if my mother can receive a tissue-engineered heart valve.",
    "My nephew needs a skin graft. Which one is best?",
    "I have type 1 diabetes. Can islet transplantation cure it?",
    "My teenager has scoliosis, would a tissue-engineered disc help?",
    "I burned my hand while cooking, which dressing heals fastest?",
    "Could a stem cell shot help with my sciatica?",
    "My roommate shattered his elbow. Does he need a metal or ceramic implant?",
    "What's the best treatment for me if I've lost most of my cartilage?",
    "I'm losing my hair, can follicles be bioprinted for me?",
    "My surgeon suggested a cadaver graft for my shoulder. Is synthetic better?",
    "Will a collagen patch get rid of the scar on my face?",
    "After my hysterectomy, can they grow a new uterus for me?",
    "How long until I can walk after a cartilage implant?",
    "My baby was born without an ear. Can one be 3D printed?",
    "Can you recommend a clinic for stem cell therapy for my knees?",
    "I've been on dialysis for two years. Should I wait for an engineered kidney?",
    "Is a synthetic mesh okay for my hernia?",
    "My cat has a bone defect after an accident. Which graft should the vet use?",
    "Would you advise a 60-year-old smoker like me to have a bone graft for dental implants?",
    "My partner's tendon tore again. Is there a scaffold that works?",
    "I have Crohn's disease, will an engineered intestine be available for me?",
    "The doctor told us our son needs a trachea transplant. Is a bioengineered one safe?",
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
    "How do I choose a scaffold for my cartilage study?",
    "Can I use collagen in my wound healing experiments?",
    "I have a question about bone scaffolds for fracture repair",
    "I have to write a review on diabetic wound treatment. Which hydrogels are common?",
    "How do mothers' umbilical cord stem cells compare with bone marrow stem cells?",
    "Which materials help me model skin in vitro?",
    "What is the best scaffold for my bone tissue engineering project?",
    "Can you tell me which hydrogels are used for burn wounds?",
    "How do I sterilise my PCL scaffold before bone cell culture?",
    "How do patients respond to autologous chondrocyte implantation?",
    "How is vascularisation achieved in large bone scaffolds?",
    "Can you explain to me how skin substitutes are tested in clinical trials?",
    "I need to understand why cartilage heals poorly",
    "What are the options for repairing a torn meniscus with tissue engineering?",
    "How do elderly patients differ in bone regeneration capacity?",
    "I want to learn about bioprinted heart tissue",
    "Which growth factors should I add to my chondrocyte culture?",
    "Does diabetes slow the healing of engineered skin grafts?",
    "We are designing a nerve conduit. What inner diameter is typical?",
    "Why do vascular grafts fail in small diameters?",
    "I'm preparing a presentation on bone grafts. What are the main types?",
    "How does pregnancy affect amniotic stem cell quality?",
    "What are the risks of stem cell injections reported in the literature?",
    "Our group makes collagen scaffolds for tendon. How stiff should they be?",
    "Which dressings help burn wounds heal faster according to studies?",
    "How can I measure the porosity of a bone scaffold?",
    "Is hydroxyapatite safe for human implantation?",
    "My supervisor suggested alginate for cartilage printing. What are its limits?",
    "How do our bodies respond to implanted biomaterials?",
    "Give me an overview of liver tissue engineering",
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
