"""BioLit Assistant web app (Streamlit). Run: uv run streamlit run app.py"""

from __future__ import annotations

import json
import sys
import time
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from biolit.answer import Answer, answer_question  # noqa: E402
from biolit.citecheck import CitationChecker  # noqa: E402
from biolit.config import MissingKeyError, data_path, load_config, openrouter_key  # noqa: E402
from biolit.index import Index  # noqa: E402
from biolit.llm import LLMError, OpenRouterLLM  # noqa: E402
from biolit.qlog import log_flag, log_query  # noqa: E402

st.set_page_config(page_title="BioLit Assistant", page_icon="📚", layout="centered")

FLAG_REASONS = ["Claim not supported by the cited paper", "Wrong or misleading science",
                "Missed relevant information", "Should have said 'not found'", "Other"]
CHECK_ICON = {"supported": "✅", "weak": "⚠️", "unsupported": "❌", "uncited": "❔"}


@st.cache_resource(show_spinner="Loading the paper index…")
def load_pipeline():
    cfg = load_config()
    idx = Index(cfg)
    _ = idx.collection, idx.model  # load once, reuse for every question
    return cfg, idx, OpenRouterLLM(cfg), CitationChecker(idx.embed_passages)


def load_manifest() -> dict:
    path = data_path("manifest.json")
    return json.loads(path.read_text()) if path.exists() else {}


def sidebar(cfg: dict, manifest: dict, n_chunks: int) -> None:
    with st.sidebar:
        st.header("About this corpus")
        counts = manifest.get("counts", {})
        years = manifest.get("year_range") or ["?", "?"]
        st.markdown(
            f"**Topic:** {cfg['corpus']['topic']}  \n"
            f"**Papers:** {counts.get('papers', '?')} open-access CC BY papers from Europe PMC "
            f"({n_chunks:,} passages)  \n"
            f"**Publication years:** {years[0]}–{years[1]}  \n"
            f"**Snapshot:** {manifest.get('created_at', '?')[:10]}  \n"
            f"**Selection:** most-cited first"
        )
        with st.expander("Exact search query"):
            st.code(manifest.get("query", cfg["corpus"]["query"]), language=None)
        st.warning("**Not a systematic review.** Only this corpus is searched: English, open-access, "
                   "mostly highly cited papers. Read the cited papers before relying on an answer.")
        st.warning("**Not medical advice.** Personal health questions are declined.")
        st.info("Questions are sent to a third-party model through OpenRouter and logged anonymously to "
                "improve the system. **Do not enter personal data.**")


def render_checks(a: Answer) -> None:
    s = a.support
    if not s or not s.get("sentences"):
        return
    rate = s["support_rate"] or 0
    label = (f"Citation check: {s['supported']}/{s['sentences']} sentences supported by their cited passage"
             + (f" · {s['weak']} weak" if s["weak"] else "")
             + (f" · {s['unsupported']} unsupported" if s["unsupported"] else "")
             + (f" · {s['uncited']} uncited" if s["uncited"] else ""))
    with st.expander(("✅ " if rate >= 0.8 else "⚠️ ") + label):
        st.caption("Automatic check (no AI call): similarity and word overlap between each sentence and the "
                   "passages it cites, plus any numbers that do not appear in the source. Not a guarantee.")
        for c in a.checks:
            if c.status == "not_factual":
                continue
            extra = f" — numbers not in source: {', '.join(c.missing_numbers)}" if c.missing_numbers else ""
            score = f" ({c.score:.2f})" if c.score is not None else ""
            st.markdown(f"{CHECK_ICON[c.status]} **{c.status}**{score}{extra}: {c.text}")


def flag_form(a: Answer, answer_id: str) -> None:
    done = st.session_state.setdefault("flagged", set())
    if answer_id in done:
        st.caption("🚩 Thanks, this answer was flagged for review.")
        return
    with st.popover("🚩 Flag wrong answer"):
        with st.form(f"flag_{answer_id}"):
            reason = st.radio("What is wrong?", FLAG_REASONS)
            comment = st.text_area("Details (optional, no personal data)", max_chars=1000)
            if st.form_submit_button("Send flag"):
                log_flag(a, st.session_state["session_id"], answer_id, reason, comment)
                done.add(answer_id)
                st.rerun()


def render(a: Answer, answer_id: str) -> None:
    if a.status == "refused":
        st.warning(a.text)
    elif a.status in ("invalid_input", "not_found"):
        st.info(a.text)
    elif a.status == "error":
        st.error(a.text)
    else:
        st.markdown(a.text)
        if "no_citations" in a.flags:
            st.warning("This answer has no citations: treat it as unverified.")
        render_checks(a)
        if a.sources:
            st.markdown("**Sources**")
            for s in a.sources:
                st.markdown(f"**[S{s.n}]** {s.reference}  \n"
                            f"[Open on Europe PMC]({s.url}) · section: *{s.section}*")
    if a.retrieved:
        with st.expander("Retrieved passages (exactly what the model was given)"):
            for s in a.retrieved:
                st.markdown(f"**[S{s.n}]** {s.title} ({s.year}) · *{s.section}* · similarity {s.score:.2f}")
                st.caption(s.text[:700] + ("…" if len(s.text) > 700 else ""))
    if a.model:
        st.caption(f"Answered by `{a.model}`{' (cached)' if a.cached else ''}")
    if a.status in ("answered", "not_found"):
        flag_form(a, answer_id)


@st.cache_resource(show_spinner="Downloading the paper index (first start only, a few minutes)…")
def fetch_index() -> None:
    from biolit.remote import ensure_index
    ensure_index()


def main() -> None:
    st.title("BioLit Assistant")
    st.caption("Answers tissue-engineering research questions **only** from open-access papers, "
               "and cites the exact papers behind every answer.")

    fetch_index()  # always: cached once per process, and concurrent first visits wait for the same download
    if not data_path("chroma").exists():
        st.error("The paper index is missing. Run the setup steps in README.md "
                 "(fetch_corpus.py, then build_index.py).")
        st.stop()
    try:
        openrouter_key()
    except MissingKeyError as exc:
        st.error(str(exc))
        st.stop()

    cfg, idx, llm, checker = load_pipeline()
    sidebar(cfg, load_manifest(), idx.count())
    st.session_state.setdefault("session_id", uuid.uuid4().hex[:12])  # random, not linked to identity

    history = st.session_state.setdefault("history", [])
    for q, a, aid in history:
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            render(a, aid)

    if q := st.chat_input("Ask a tissue-engineering research question"):
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            start = time.monotonic()
            with st.spinner("Searching the papers and writing a cited answer…"):
                try:
                    a = answer_question(q, idx, llm, cfg, checker=checker)
                except LLMError as exc:
                    a = Answer(q, "error", f"The language model is unavailable right now: {exc}")
            aid = uuid.uuid4().hex[:12]
            log_query(a, st.session_state["session_id"], aid, time.monotonic() - start)
            render(a, aid)
        history.append((q, a, aid))


main()
