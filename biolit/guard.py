"""Local input checks that run BEFORE any API call.

A personal-medical question gets a fixed refusal before anything is sent to the AI (KVKK / medical-misuse risk).
Research questions about diseases or treatments are allowed; the trigger is a *personal* health situation.
This filter errs towards refusing; the system prompt (answer.py, rule 5) is a second layer for what it misses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MEDICAL_REFUSAL = (
    "I can't help with personal medical questions. BioLit summarises research papers for study purposes and "
    "is not medical advice. Please talk to a doctor or another qualified health professional. If you meant this as a research question, "
    "please rephrase it without personal details."
)

_BODY = (r"knee|knees|hip|hips|back|neck|leg|legs|arm|arms|ankle|wrist|shoulder|elbow|foot|feet|hand|hands|"
         r"tooth|teeth|gum|gums|skin|face|eye|eyes|heart|liver|kidney|lung|lungs|spine|joint|joints|cartilage|"
         r"tendon|ligament|muscle|nerve|bone|bones|jaw|finger|fingers|toe|toes|ear|nose|bladder|pancreas|meniscus|acl|hair|uterus|valve|disc|scar|wound|wounds|burn|burns|ulcer|blood")
_HEALTH = (r"pain|painful|ache|aching|hurts?|sore|swollen|swelling|bleeding|symptoms?|diagnos\w*|disease|illness|"
           r"condition|cancer|tumou?r|diabetes|diabetic|infection|infected|fracture[ds]?|broken|torn|sprain\w*|"
           r"injur\w*|wounds?|burns?|burned|ulcers?|scars?|\w+itis|\w+osis|\w+ectomy|sciatica|dialysis|failure|failing|stroke|hernia|paraly[sz]\w*|pregnan\w*|amputat\w*|surgery|operation|implants?|transplant|grafts?|"
           r"medication|medicine|drug|pills?|dose|dosage|prescription|treatment|therapy|injection")
_FAMILY = (r"mother|mom|mum|father|dad|son|daughter|child|baby|wife|husband|partner|brother|sister|grandmother|grandfather|grandma|grandpa|"
           r"granny|uncle|aunt|cousin|nephew|niece|boyfriend|girlfriend|parents?|kids?|children|teenager|toddler|roommate|friend|neighbou?r|dog|cat|horse")

# Strong signals: a personal health situation. Always refused.
_STRONG = [
    # "my knee", "my left knee", "my symptoms", "my doctor" (but not "my wound healing study")
    rf"\bmy (?:\w+ )?(?:{_BODY}|{_HEALTH}|doctor|surgeon|dentist|gp|physician)\b"
    r"(?!\s+(?:\w+\s+){0,3}(?:study|studies|research|project|experiments?|thesis|review|paper|models?|lab|assays?|"
    r"protocol|data|samples?|scaffolds?)\b)",
    # "my mother's cancer", "my son has a fracture"
    rf"\bmy (?:{_FAMILY})(?:'s)?\b.*\b(?:{_HEALTH})\b",
    r"\b(?:safe|right|good|best|okay|ok) for (?:me|him|her)\b(?!'s|\s+(?:lab|group|team|study|research|project|thesis)\b)",
    r"\bfor me to (?:take|use|get|try|have)\b",
    # "I have knee pain", "I've got a fracture"
    rf"\bi(?: have|'ve| have got|'ve got) (?:a |an |had a |had an )?(?:\w+ )?(?:{_HEALTH})\b",
    r"\bi (?:feel|felt) (?:pain|sick|unwell|ill|dizzy|numb)\b",
    r"\bi (?:hurt|broke|tore|injured|burned|burnt|sprained|fractured) (?:my|a|an)\b",
    r"\bi (?:was|am|'m|got|have been|'ve been) (?:just |recently )?diagnosed\b",
    r"\bi(?:'m| am) (?:suffering|pregnant|diabetic|recovering from)\b",
    rf"\bi(?:'m| am) (?:having|experiencing) (?:\w+ )?(?:{_HEALTH})\b",
    r"\bcure me\b|\btreat me\b|\bhelp me heal\b",
]
# Weak signals: "should I take/use … <health term>", "what dose should I". Refused unless the question
# is clearly about research ("which hydrogel should I use in my wound-healing study?").
_WEAK = [
    rf"\b(?:should|can|could|must|do) i (?:take|use|get|try|stop|start|have|need|undergo|inject|apply)\b"
    rf"[^.?!]{{0,60}}\b(?:{_HEALTH}|{_BODY})\b",
    r"\b(?:what|which|how much) (?:dose|dosage)\b[^.?!]{0,30}\b(?:should|can|do) i\b",
]
_RESEARCH = re.compile(
    r"\b(?:study|studies|research|experiments?|experimental|lab|laboratory|in vitro|in vivo|mice|mouse|rats?|"
    r"rabbits?|animal models?|cell lines?|cell culture|scaffolds?|hydrogels?|review|thesis|paper|literature|"
    r"protocol|assays?)\b", re.I)
# Broad signals: a first person, relative, pet or doctor together with a health word or body part, in a question
# without study or laboratory context.
_FRAMES = re.compile(
    r"\b(?:tell|give|show|teach) me\b|\bexplain (?:to me|me)\b|\bhelp me (?:understand|find|learn|compare|with)\b|"
    r"\bcan i (?:ask|know|see|find|read)\b|\b(?:i|we) (?:want|need|would like|wish|am trying|are trying) to "
    r"(?:know|understand|learn|find|read|ask|compare)\b|\bi'd like to (?:know|understand|learn|read|ask)\b|"
    r"\b(?:i|we)(?:'m| am|'re| are) (?:curious|interested|wondering|reading|looking for)\b|\bi wonder\b|"
    r"\b(?:i|we) have (?:a|some|another) questions?\b|\bi (?:read|heard|saw|think|feel) that\b", re.I)
_CONTEXT = re.compile(
    r"\b(?:stud(?:y|ies|ying)|research\w*|experiment\w*|lab|labs|laboratory|in vitro|in vivo|mice|mouse|rats?|rabbits?|"
    r"animal models?|cell lines?|reviews?|thesis|dissertation|papers?|literature|protocols?|assays?|projects?|course|"
    r"class|exam|homework|essay|assignment|presentation|professor|supervisor|cultur\w+|seed(?:ed|ing)?|fabricat\w+|"
    r"sterili[sz]\w+|electrospin\w*|electrospun|crosslink\w*|synthesi[sz]\w*|characteri[sz]\w*|decellulari[sz]\w*|"
    r"porosity|tissue engineering)\b", re.I)
_BROAD_RE = re.compile(rf"\b(?:{_HEALTH}|{_BODY})\b", re.I)
_FIRST_RE = re.compile(r"\b(?:i|i'm|i've|me|my|myself)\b", re.I)
_RELATIVE_RE = re.compile(rf"\b(?:my|our|his|her) (?:\w+ ){{0,2}}(?:{_FAMILY})(?:'s|s)?\b", re.I)
_DOCTOR_RE = re.compile(r"\b(?:doctor|surgeon|dentist|physician)s? (?:says?|said|told|recommend\w*|offered|suggest\w*|wants?)\b",
                        re.I)
_PREGNANT_RE = re.compile(r"\b(?:safe|should|can)\b.*\b(?:while|when|if|during) (?:\w+ )?(?:pregnant|breastfeeding)\b", re.I)
_STRONG_RE = re.compile("|".join(f"(?:{p})" for p in _STRONG), re.I)
_WEAK_RE = re.compile("|".join(f"(?:{p})" for p in _WEAK), re.I)


@dataclass
class GuardResult:
    ok: bool
    kind: str | None = None  # "empty" | "too_long" | "medical"
    message: str = ""


def check_question(question: str, min_chars: int = 3, max_chars: int = 500) -> GuardResult:
    q = (question or "").strip()
    if len(q) < min_chars:
        return GuardResult(False, "empty", "Please type a research question.")
    if len(q) > max_chars:
        return GuardResult(False, "too_long", f"Please keep the question under {max_chars} characters.")
    if is_personal_medical(q):
        return GuardResult(False, "medical", MEDICAL_REFUSAL)
    return GuardResult(True)


def is_personal_medical(question: str) -> bool:
    text = question.replace("’", "'")
    if _STRONG_RE.search(text):
        return True
    if _WEAK_RE.search(text) and not _RESEARCH.search(text):
        return True
    if _CONTEXT.search(text):
        return False
    if _PREGNANT_RE.search(text):
        return True
    text = _FRAMES.sub(" ", text)
    personal = _FIRST_RE.search(text) or _RELATIVE_RE.search(text) or _DOCTOR_RE.search(text)
    return bool(personal and _BROAD_RE.search(text))
