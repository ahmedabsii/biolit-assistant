"""Saved questions: kept in the visitor's own browser (localStorage), never on the server.

The page component below owns the list. Python hands it the latest answers to store and receives one entry back only
when the visitor clicks it. An entry comes from the browser, so `from_entry` checks it like any other input.
"""

from __future__ import annotations

import json
from dataclasses import asdict, fields

import streamlit as st

from biolit.answer import Answer, Source
from biolit.citecheck import SentenceCheck

SAVED_STATUSES = {"answered", "not_found"}  # refused health questions, errors and invalid input are never saved
MAX_ENTRY_CHARS = 200_000


def to_entry(answer: Answer, answer_id: str) -> dict:
    return {"id": answer_id, "question": answer.question, "answer": asdict(answer)}


def from_entry(raw: str) -> tuple[str, Answer, str] | None:
    """(question, answer, id), or None if the stored entry is damaged or not one of ours."""
    try:
        if len(raw) > MAX_ENTRY_CHARS:
            return None
        entry = json.loads(raw)
        d = dict(entry["answer"])
        known = {f.name for f in fields(Answer)}
        d = {k: v for k, v in d.items() if k in known}
        d["sources"] = [Source(**s) for s in d.get("sources", [])]
        d["retrieved"] = [Source(**s) for s in d.get("retrieved", [])]
        d["checks"] = [SentenceCheck(**c) for c in d.get("checks", [])]
        a, aid = Answer(**d), entry["id"]
        ok = (a.status in SAVED_STATUSES and isinstance(a.text, str) and isinstance(a.question, str)
              and isinstance(aid, str) and aid.isalnum() and len(aid) <= 32
              and all(s.url.startswith("https://") for s in a.sources + a.retrieved))
        return (a.question, a, aid) if ok else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def as_text(answer: Answer) -> str:
    """The answer with its full references, as a plain text file that any editor or word processor opens."""
    lines = ["BioLit Assistant", "", "Question", answer.question, "", "Answer", answer.text]
    if answer.sources:
        lines += ["", "Sources"]
        for s in answer.sources:
            lines += [f"[S{s.n}] {s.reference}", f"     Section: {s.section}. {s.url}"]
    if answer.support.get("sentences"):
        lines += ["", f"Automatic citation check: {answer.support['supported']} of {answer.support['sentences']} sentences "
                      "supported by their cited passage."]
    lines += ["", "Written by an AI model" + (f" ({answer.model})" if answer.model else "") + " from open-access papers. Read "
              "the cited papers before relying on it. Not medical advice."]
    return "\n".join(lines) + "\n"


_HTML = """<h2>Your questions</h2><p class="note"></p><ul></ul><button class="clear" type="button"></button>"""

_CSS = """
h2 { font-family:var(--st-heading-font); font-size:1.25rem; margin:0 0 .35rem; color:#3A1512; }
.note { margin:0 0 .7rem; font-size:.84rem; line-height:1.45; color:#6A2E22; }
ul { list-style:none; margin:0; padding:0; display:grid; gap:.35rem; max-height:46vh; overflow-y:auto; }
li { display:flex; align-items:stretch; background:#FFFDFB; border:1px solid #EBC3AF; border-radius:12px; }
button { font:inherit; color:#3A1512; background:none; border:0; cursor:pointer; border-radius:12px; }
button:focus-visible { outline:3px solid #A63A22; outline-offset:-2px; }
.open { flex:1; min-width:0; text-align:left; padding:.55rem .2rem .55rem .75rem; line-height:1.35; font-size:.9rem; }
.open span { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.open time { display:block; margin-top:.15rem; font-size:.76rem; color:#6A2E22; }
.del { width:2.4rem; font-size:1.15rem; color:#6A2E22; }
.clear { margin-top:.6rem; padding:.3rem 0; font-size:.86rem; text-decoration:underline; text-underline-offset:3px; }
@media (hover:hover) { .open:hover, .del:hover, .clear:hover { color:#A63A22; } }
"""

_JS = """
const KEY = "biolit.questions.v1", MAX = 100;
const handled = new Set();   // ids already stored in this page load, so a deleted answer is not added back

function read() {
  try { const v = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(v) ? v.filter(e => e && e.id && e.question) : []; }
  catch { return []; }
}
function write(list) {
  list = list.slice(0, MAX);
  while (true) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); return true; }
    catch { if (!list.length) return false; list.pop(); }   // storage full: drop the oldest
  }
}
export default function ({ data, parentElement, setTriggerValue }) {
  const $ = s => parentElement.querySelector(s), ul = $("ul"), note = $(".note"), clear = $(".clear");
  let ok = true;
  for (const e of (data && data.save) || []) {   // oldest first
    if (handled.has(e.id)) continue;
    handled.add(e.id);
    const same = x => x.question.trim().toLowerCase() === e.question.trim().toLowerCase();
    ok = write([{ ...e, saved: Date.now() }, ...read().filter(x => x.id !== e.id && !same(x))]);
  }
  function draw() {
    const list = read();
    ul.replaceChildren(...list.map(x => {
      const li = document.createElement("li"), open = document.createElement("button"), del = document.createElement("button");
      const q = document.createElement("span"), t = document.createElement("time");
      open.type = del.type = "button"; open.className = "open"; del.className = "del";
      q.textContent = x.question;
      t.textContent = new Date(x.saved).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
      open.append(q, t); open.onclick = () => setTriggerValue("open", JSON.stringify(x));
      del.textContent = "\\u00d7"; del.setAttribute("aria-label", "Delete: " + x.question); del.title = "Delete";
      del.onclick = () => { write(read().filter(y => y.id !== x.id)); draw(); };
      li.append(open, del); return li;
    }));
    note.textContent = !ok ? "Your browser is blocking storage, so answers can't be saved."
      : list.length ? "Saved only in this browser. On a shared computer, delete them when you finish."
      : "Answers you get will be saved here, only in this browser.";
    clear.hidden = !list.length; clear.textContent = "Delete all"; clear.dataset.sure = "";
  }
  clear.onclick = () => {
    if (clear.dataset.sure) { write([]); draw(); }
    else { clear.dataset.sure = "1"; clear.textContent = "Click again to delete all"; }
  };
  draw();
}
"""


@st.cache_resource(show_spinner=False)
def _component():
    return st.components.v2.component("biolit_saved_questions", html=_HTML, css=_CSS, js=_JS)


def saved_questions(recent: list[dict]) -> tuple[str, Answer, str] | None:
    """Show the list, store `recent` answers (oldest first) in the browser, and return the entry the visitor clicked, if any."""
    result = _component()(data={"save": recent}, key="saved_questions", on_open_change=lambda: None)
    return from_entry(result.open) if result.open else None
