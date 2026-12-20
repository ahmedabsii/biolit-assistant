"""BioLit Assistant web app (Streamlit). Run: uv run streamlit run app.py"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from biolit.answer import Answer, answer_question  # noqa: E402
from biolit.config import MissingKeyError, data_path, load_config, openrouter_key  # noqa: E402
from biolit.index import Index  # noqa: E402
from biolit.llm import LLMError, OpenRouterLLM  # noqa: E402

st.set_page_config(page_title="BioLit Assistant", page_icon="📚", layout="centered")


@st.cache_resource(show_spinner="Loading the paper index…")
def load_pipeline():
    cfg = load_config()
    idx = Index(cfg)
    _ = idx.collection, idx.model  # load once, reuse for every question
    return cfg, idx, OpenRouterLLM(cfg)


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
        st.info("Questions are sent to a third-party model through OpenRouter. "
                "**Do not enter personal data.**")


def render(a: Answer) -> None:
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


@st.cache_resource(show_spinner="Downloading the paper index (first start only, about a minute)…")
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

    cfg, idx, llm = load_pipeline()
    sidebar(cfg, load_manifest(), idx.count())

    history = st.session_state.setdefault("history", [])
    for q, a in history:
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            render(a)

    if q := st.chat_input("Ask a tissue-engineering research question"):
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            with st.spinner("Searching the papers and writing a cited answer…"):
                try:
                    a = answer_question(q, idx, llm, cfg)
                except LLMError as exc:
                    a = Answer(q, "error", f"The language model is unavailable right now: {exc}")
            render(a)
        history.append((q, a))


main()
