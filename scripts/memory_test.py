"""Which conversation memory helps BioLit understand follow-up questions?

16 follow-up questions are asked after real BioLit answers (from eval/results/r2.json). Each memory design turns the
follow-up into a search question. Score: the share of the papers found by a hand-written, complete version of the
question that the design's question also finds (top 5 passages). Two instruction wordings were tried (1 and 2).
"Long" conversations have 10 earlier questions. All follow-ups of a design go to the AI in one request to save the
free quota. Replies are cached, so a rerun costs no requests. Writes eval/results/memory_test.md and .json.

    uv run python scripts/memory_test.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from biolit.config import load_config  # noqa: E402
from biolit.index import Index  # noqa: E402
from biolit.llm import LLMError, OpenRouterLLM  # noqa: E402

OUT = ROOT / "eval" / "results"
MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
# (ids of earlier questions, follow-up question, what the person means)
CASES = [
    ("F2","What is it exactly?","What is cell electrospinning?"),
    ("C1","Which one is cheaper to produce?","Are natural or synthetic biopolymers cheaper to produce for tissue engineering scaffolds?"),
    ("C1 C2","What about the second one for cartilage?","How does gelatin perform as a scaffold material for cartilage tissue engineering?"),
    ("C1 C2 F12","Going back to the two materials you compared, which is better for wound healing?","Is chitosan or gelatin better for wound healing?"),
    ("C2 F12 F9 F4","Does the gelatin-rich blend you mentioned work for nerve repair?","Do gelatin-rich chitosan-gelatin blends work for nerve repair?"),
    ("F1","What is SVF?","What is the stromal vascular fraction (SVF) of adipose tissue?"),
    ("F1 F2","Which of the two cell sources is less painful to collect from?","Is harvesting mesenchymal stem cells from adipose tissue less painful than from bone marrow?"),
    ("F3","Why wait two weeks before the second drug?","Why is alendronate released about two weeks after BMP-2 for bone regeneration?"),
    ("F5 F3","What does the small molecule from the first answer do?","What does the small-molecule activator LYN-1604 do to osteoclasts?"),
    ("F7","How is it different from a normal dressing?","How does an injectable gelatin metal tea polyphenol hydrogel differ from conventional wound dressings for diabetic wounds?"),
    ("F10 F11","How did they measure recovery in the first one?","How was functional recovery measured in rat sciatic nerve repair with olfactory ensheathing cells in a carbon nanotube conduit?"),
    ("F4","And PLGA?","How quickly does PLGA degrade in physiological saline at body temperature?"),
    ("F9","Is it toxic?","Are gold nanoparticles in collagen toxic to mesenchymal stem cells?"),
    ("F2 F10 F7 F12","Going back to my first question, does high voltage harm the cells?","Does high voltage harm cells during cell electrospinning?"),
    ("F7 F12","How is 3D bioprinting used for heart tissue?","How is 3D bioprinting used for heart tissue?"),
    ("F1","What is decellularised extracellular matrix?","What is decellularised extracellular matrix?"),
]
RULE_1 = ("Below are independent conversations between a user and BioLit, a tissue-engineering literature assistant. For each, rewrite the user's NEW question "
"so it can be understood on its own, using that conversation only to work out what it refers to. Do not answer it and do not add facts. "
"If it is already complete, or about a new topic, return it unchanged. Reply with ONLY a JSON object mapping conversation number to the rewritten question.\n\n")
RULE_2 = ("Below are independent conversations between a user and BioLit, a tissue-engineering literature assistant. For each, rewrite the user's NEW question "
"so it can be understood on its own, using that conversation only to work out what it refers to. Name every material, cell type, tissue and method it refers to, written out in full, so that no words like it, that one, the first answer or you mentioned remain. Do not answer it and do not add facts. "
"If it is already complete, or about a new topic, return it unchanged. Reply with ONLY a JSON object mapping conversation number to the rewritten question.\n\n")
PADDING = ["F8", "F6", "F13", "F14", "F15", "F12", "F9", "F4", "F3", "F10"]  # other topics, to make chats long
FIRST_STAYS_FIRST = (8, 13)  # these follow-ups refer to the first answer or question

cfg = load_config()
rag = {r["case"]["id"]: r["rag"] for r in json.loads((OUT / "r2.json").read_text(encoding="utf-8"))}


def turn(i: str) -> tuple[str, str]:
    return rag[i]["question"], re.sub(r"\s*\[S\d+\]", "", rag[i]["text"])


def long_chat(n: int) -> list[tuple[str, str]]:
    own = CASES[n][0].split()
    pad = [p for p in PADDING if rag[p]["status"] == "answered" and p not in own][:10 - len(own)]
    return [turn(i) for i in (own[:1] + pad + own[1:] if n in FIRST_STAYS_FIRST else pad + own)]


def qa(t) -> str:
    return f"User: {t[0]}\nBioLit: {t[1]}"


def whole(chat) -> str:
    return "\n".join(map(qa, chat))


def latest_answer(chat) -> str:  # last 3 questions + latest answer
    return "\n".join(f"User: {q}" for q, _ in chat[-3:-1]) + ("\n" if len(chat) > 1 else "") + qa(chat[-1])


def recent(chat) -> str:  # last 3 questions with answers, older questions without
    return "\n".join([f"User: {q}" for q, _ in chat[:-3]] + [qa(t) for t in chat[-3:]])


def ask(prompt: str) -> dict[int, str]:
    c = copy.deepcopy(cfg)
    c["llm"].update(models=[MODEL], timeout_s=150, max_tokens=5000)
    llm = OpenRouterLLM(c)
    for attempt in range(3):
        try:
            text = llm.chat([{"role": "user", "content": prompt}]).text
            break
        except LLMError:
            if attempt == 2:
                raise
            time.sleep(15)
    return {int(k): v for k, v in json.loads(text[text.index("{"):text.rindex("}") + 1]).items()}


def rewrite(rule: str, contexts: list[str]) -> list[str]:
    d = ask(rule + "\n\n".join(f"### Conversation {i}\n{x}\nNEW question: {CASES[i][1]}" for i, x in enumerate(contexts)))
    return [d[i] for i in range(len(CASES))]


def summarise(length: str, contexts: dict[int, str]) -> dict[int, str]:
    return ask(f"Summarise each independent conversation below in {length}, for use as memory in later questions. "
               "Reply with ONLY a JSON object mapping conversation number to summary.\n\n"
               + "\n\n".join(f"### Conversation {i}\n{x}" for i, x in contexts.items()))


def main() -> None:
    n = range(len(CASES))
    short, long = [[turn(i) for i in c[0].split()] for c in CASES], [long_chat(i) for i in n]
    with ThreadPoolExecutor(3) as ex:
        s = ex.submit(summarise, "one or two sentences (at most 50 words)",
                      {i: recent(t) if len(t) < 4 else whole(t) for i, t in enumerate(short)})
        halves = [ex.submit(summarise, "at most 120 words", {i: whole(long[i]) for i in h}) for h in (n[:8], n[8:])]
        short_sum, long_sum = s.result(), {**halves[0].result(), **halves[1].result()}
        jobs = {
            ("short", "Summary of the chat, instruction 1"): (RULE_1, [short_sum[i] for i in n]),
            ("short", "Summary of the chat, instruction 2"): (RULE_2, [short_sum[i] for i in n]),
            ("short", "Last 3 questions + latest answer"): (RULE_1, [latest_answer(t) for t in short]),
            ("short", "Last 3 questions with answers + older questions"): (RULE_1, [recent(t) for t in short]),
            ("short", "Whole chat, instruction 2"): (RULE_2, [whole(t) for t in short]),
            ("long", "Summary of the chat, instruction 2"): (RULE_2, [long_sum[i] for i in n]),
            ("long", "Whole chat, instruction 2"): (RULE_2, [whole(t) for t in long]),
        }
        futures = {k: ex.submit(rewrite, *v) for k, v in jobs.items()}
        questions = {("any", "No memory (now)"): [c[1] for c in CASES],
                     ("short", "Earlier questions joined to the new one"):
                         [" ".join([q for q, _ in t] + [c[1]]) for t, c in zip(short, CASES)],
                     **{k: f.result() for k, f in futures.items()}}

    index = Index(cfg)

    def papers(q: str) -> set[str]:
        return {c["metadata"]["pmcid"] for c in index.retrieve(q, 5)}

    target = [papers(c[2]) for c in CASES]
    rows = []
    for (length, design), qs in questions.items():
        score = [len(target[i] & papers(q)) / len(target[i]) for i, q in enumerate(qs)]
        rows.append({"chat": length, "design": design, "mean": sum(score) / len(score),
                     "found_none": sum(x == 0 for x in score), "questions": qs, "scores": score})
        print(f"{length:6}{design:50}{rows[-1]['mean']:.0%}  found none: {rows[-1]['found_none']}")

    OUT.joinpath("memory_test.json").write_text(json.dumps(
        {"model": MODEL, "cases": [{"earlier": c[0].split(), "follow_up": c[1], "meant": c[2]} for c in CASES],
         "short_summaries": short_sum, "long_summaries": long_sum, "results": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    md = ["# Which conversation memory works for follow-up questions?", "",
          (__doc__ or "").split("\n\n")[1].replace("\n", " "), "", f"AI model: {MODEL}. Short chats: 1-4 earlier questions; long chats: 10 "
          f"(at most {max(len(whole(t).split()) for t in long):,} words).", "",
          "| Chat | What is remembered | Papers also found | Follow-ups where none were found |", "|---|---|---|---|"]
    md += [f"| {r['chat']} | {r['design']} | {r['mean']:.0%} | {r['found_none']} of {len(CASES)} |" for r in rows]
    md += ["", "**Reading it:** in long chats a summary lost which topic came last, while the whole chat still worked. "
           "Differences of a few points mean nothing here.", "",
           "**Limits:** 16 questions written by the system builder, one AI model, one run, and follow-ups sent together in one "
           "request instead of one by one. Instruction 2 was written after seeing the first results. The long summary was made in one step, not updated after every answer, and some "
           "summaries were longer than the 120 words asked for. The first attempt to summarise all long chats in one "
           "request gave an unusable reply, so it was split into two.", "", "## Every rewritten question", ""]
    for i, c in enumerate(CASES):
        md += [f"### {i + 1}. {c[1]}", "", f"Meant: {c[2]}  ", f"Earlier questions: {c[0]}", "",
               "| Chat | What is remembered | Question used for the search | Papers also found |", "|---|---|---|---|"]
        md += [f"| {r['chat']} | {r['design']} | {r['questions'][i]} | {r['scores'][i]:.0%} |" for r in rows] + [""]
    OUT.joinpath("memory_test.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
