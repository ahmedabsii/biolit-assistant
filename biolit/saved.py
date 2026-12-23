"""Saved questions: kept in the visitor's own browser (localStorage), never on the server.

The page component below owns the list. An entry is a whole conversation. Python hands over the latest ones to store and
receives one back only when the visitor clicks it. An entry comes from the browser, so `from_entry` checks it like any other input.
"""

from __future__ import annotations

import json
from dataclasses import asdict, fields

import streamlit as st

from biolit.answer import Answer, Source
from biolit.citecheck import SentenceCheck

SAVED_STATUSES = {"answered", "not_found"}  # refused health questions, errors and invalid input are never saved
MAX_ENTRY_CHARS = 2_000_000
Item = tuple[str, Answer, str]  # question, answer, answer id: the same shape as the app's conversation history


def _compact(d: dict) -> dict:
    """Leave out passage text the app never shows again, so that many conversations fit in the browser."""
    return {**d, "sources": [{**s, "text": ""} for s in d["sources"]],
            "retrieved": [{**s, "text": s["text"][:701]} for s in d["retrieved"]]}


def to_entry(conversation_id: str, history: list[Item]) -> dict | None:
    """One conversation, without declined questions and errors. None if nothing in it should be saved."""
    items = [{"id": aid, "question": q, "answer": _compact(asdict(a))} for q, a, aid in history if a.status in SAVED_STATUSES]
    return {"id": conversation_id, "items": items} if items else None


def _valid_id(x) -> bool:
    return isinstance(x, str) and x.isalnum() and len(x) <= 32


def _item(entry: dict) -> Item | None:
    known = {f.name for f in fields(Answer)}
    d = {k: v for k, v in entry["answer"].items() if k in known}
    d["sources"] = [Source(**s) for s in d.get("sources", [])]
    d["retrieved"] = [Source(**s) for s in d.get("retrieved", [])]
    d["checks"] = [SentenceCheck(**c) for c in d.get("checks", [])]
    a, aid = Answer(**d), entry["id"]
    ok = (a.status in SAVED_STATUSES and isinstance(a.text, str) and isinstance(a.question, str) and _valid_id(aid)
          and all(s.url.startswith("https://") for s in a.sources + a.retrieved))
    return (a.question, a, aid) if ok else None


def from_entry(raw: str) -> tuple[str, list[Item]] | None:
    """(conversation id, its questions and answers), or None if the stored entry is damaged or not one of ours."""
    try:
        if len(raw) > MAX_ENTRY_CHARS:
            return None
        entry = json.loads(raw)
        items = [_item(e) for e in entry["items"]]
        ids = [i[2] for i in items if i]
        good = _valid_id(entry["id"]) and items and None not in items and len(set(ids)) == len(ids)
        return (entry["id"], items) if good else None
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
const handled = new Set();   // conversation states already stored in this page load: a deleted one is not added back

function read() {
  try { const v = JSON.parse(localStorage.getItem(KEY)); 
    // the first version stored single questions: turn them into conversations of one
    return (Array.isArray(v) ? v : []).filter(Boolean)
      .map(e => e.items ? e : { id: e.id, saved: e.saved, items: [{ id: e.id, question: e.question, answer: e.answer }] })
      .filter(e => e.id && e.items.length && e.items.every(i => i && i.question)); }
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
    const state = e.id + ":" + e.items.length;
    if (handled.has(state)) continue;
    handled.add(state);
    const only = x => x.items.length === 1 ? x.items[0].question.trim().toLowerCase() : null;
    const repeat = x => only(e) !== null && only(x) === only(e);   // the same single question asked again
    ok = write([{ ...e, saved: Date.now() }, ...read().filter(x => x.id !== e.id && !repeat(x))]);
  }
  function draw() {
    const list = read();
    ul.replaceChildren(...list.map(x => {
      const li = document.createElement("li"), open = document.createElement("button"), del = document.createElement("button");
      const q = document.createElement("span"), t = document.createElement("time");
      open.type = del.type = "button"; open.className = "open"; del.className = "del";
      q.textContent = x.items[0].question;
      t.textContent = (x.items.length > 1 ? x.items.length + " questions \\u00b7 " : "") + new Date(x.saved).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
      open.append(q, t); open.onclick = () => setTriggerValue("open", JSON.stringify(x));
      del.textContent = "\\u00d7"; del.setAttribute("aria-label", "Delete: " + x.items[0].question); del.title = "Delete";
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


def saved_questions(recent: list[dict]) -> tuple[str, list[Item]] | None:
    """Show the list, store `recent` conversations (oldest first) in the browser, and return the one the visitor clicked, if any."""
    result = _component()(data={"save": recent}, key="saved_questions", on_open_change=lambda: None)
    return from_entry(result.open) if result.open else None
