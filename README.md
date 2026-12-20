# BioLit Assistant

> **Paused mid-Round 2.** See [ROUND2_STATUS.md](ROUND2_STATUS.md) for where we stopped and the next steps.

A read-only RAG assistant that answers **tissue-engineering research questions only from open-access papers**
and cites the exact papers behind every answer. SGN 210 project (AGÜ). **Round 2 in progress** (Round 1 is frozen at git tag `round-1`).

- Corpus: the 4,000 most-cited open-access, CC BY, English papers with "tissue engineering" in the title or abstract
  (Europe PMC), split into 123,210 passages (Round 1: 500 papers).
- Retrieval: `BAAI/bge-small-en-v1.5` embeddings in a local Chroma database, top 5 passages per question, at most
  2 from the same paper.
- Answers: a free OpenRouter model that may only use those 5 passages, cites `[S1]…[S5]`, or replies
  "not found in the sources". **References are built from paper metadata, never written by the model.**
- Personal medical questions are refused **on your computer**, before anything is sent anywhere.
- Each answer gets an **automatic citation check** (no AI call): is every sentence supported by the passage it cites?
- Questions are logged anonymously and users can **flag a wrong answer** (`logs/`, gitignored).

---

## 1. Setup (once)

Needs Linux/macOS/Windows with Python 3.12 and [uv](https://docs.astral.sh/uv/). A GPU is optional (embedding
on CPU is much slower: about 2 h on a GPU for the 4,000-paper index, many hours on CPU).

```bash
uv sync                       # installs everything into .venv (~3 GB, mostly PyTorch)
cp .env.example .env          # then paste your key from https://openrouter.ai/keys into .env
```

`.env` is gitignored. **Never commit or share the key** (team charter rule).

## 2. Build the data (once; ~10 min download + index time)

Each step is a gate: it prints PASS/FAIL and exits non-zero if the data is not ready.

```bash
uv run python scripts/check_sources.py     # Europe PMC, PubMed E-utilities, OpenRouter reachable?
uv run python scripts/fetch_corpus.py      # 4,300 records -> 4,000 clean papers (data/papers.jsonl), ~8 min
uv run python scripts/data_report.py       # readiness gate -> data/reports/data_report.md
uv run python scripts/build_index.py       # chunk + embed + store (data/chroma), reruns skip unchanged passages
uv run python scripts/retrieval_check.py   # retrieval gate, no LLM -> eval/results/retrieval_r1.md
```

## 3. Use it

```bash
uv run streamlit run app.py                                         # web app at http://localhost:8501
uv run python scripts/ask.py "What scaffold materials are used for bone tissue engineering?"
uv run python scripts/search.py "chitosan scaffolds for cartilage"   # retrieval only, no LLM, no key
```

## 4. Test and evaluate

```bash
uv run pytest                        # offline tests: parser, chunking, guard, citations, citation check, logs, LLM client
uv run pytest --run-network          # + live checks: Europe PMC query, configured free models still exist
uv run python scripts/run_eval.py --round 2   # 50 cases, RAG vs same LLM without retrieval -> eval/results/r2.md
uv run python scripts/retrieval_check.py --file eval/questions_r2.yaml   # retrieval only, no LLM
```

`run_eval.py` caches every model response in `data/llm_cache.jsonl`, so reruns cost no quota. Two members then
fill the **Human rating** table in `eval/results/r1.md` (as required by the proposal).

---

## How it works (for the individual defence)

```
question ─► guard.py ──(personal medical? empty? too long?)──► fixed refusal, 0 API calls
              │ ok
              ▼
        index.py: embed question (bge-small + query prefix) ─► Chroma cosine search ─► top 5 passages
              │
              ▼
        answer.py: prompt = rules + [S1]..[S5] passages + question ─► llm.py (OpenRouter free model)
              │
              ▼
        model text ─► "not found in the sources"? ─► not-found message, no sources
              │ else
              ▼
        keep only valid [S#] markers (S9 → removed + flagged), strip any URL/DOI the model wrote,
        build references from Chroma metadata (title, authors, year, journal, DOI, Europe PMC link)
```

| Step | File | Key decision | Why |
|---|---|---|---|
| Source check | `scripts/check_sources.py` | Check every source before downloading | Proposal: data must be accessible first |
| Search | `biolit/sources.py` | `TITLE_ABS:"tissue engineering" AND OPEN_ACCESS:y AND LICENSE:"cc by" AND HAS_FT:y AND LANG:eng`, most-cited first | Title/abstract match keeps papers on topic (12,709 vs 58,964 hits). Default ordering returned mostly 2026 papers and editorials |
| Full text | `scripts/fetch_corpus.py` | NCBI PMC `efetch` in batches of 20, Europe PMC `fullTextXML` as fallback | Europe PMC took ~14 s per paper (≈2 h total); NCBI took 40 s for all 560 |
| Cleaning | `biolit/jats.py` | Keep title, abstract, body sections with headings; drop references, acknowledgements, conflicts, contributions, tables, figures, citation markers | Only scientific text should be retrieved; XML parsed without entity resolution (safe for untrusted files) |
| Chunking | `biolit/chunking.py` | ~300 words, 50 overlap, never across sections, title + section prefixed for embedding | Fits the 512-token embedder; a passage keeps its context |
| Embedding | `biolit/index.py` | `bge-small-en-v1.5`, normalised, cosine | Small and fast on the 8 GB GPU / low free RAM; retrieval gate 10/10 |
| Store | `biolit/index.py` | Chroma on disk, `upsert` with a content hash | Rebuilds are idempotent and only re-embed changed passages |
| Prompt | `biolit/answer.py` | Answer only from sources, `[S#]` after each claim, exact "not found in the sources" | Grounding + machine-checkable citations |
| Citations | `biolit/answer.py` | References come from metadata; invalid markers and model-written URLs/DOIs removed and flagged | Proposal risk: invented references |
| LLM | `biolit/llm.py` | `google/gemma-4-31b-it:free`, then `nvidia/nemotron-3-ultra-550b-a55b:free`, then `openrouter/free`; reasoning turned off, next model on 429/404, response cache | Free models disappear and are rate-limited; reasoning models otherwise return empty answers; fails loudly if the key is missing |
| Guard | `biolit/guard.py` | Rule-based personal-medical detector runs before retrieval and before any API call | Medical misuse risk; personal health text never leaves the machine (KVKK) |
| UI | `app.py` | Corpus scope, snapshot date and three notices always visible; retrieved passages viewable | Coverage-bias and over-reliance mitigations |

## Current results (9 Dec 2026)

| Gate | Result |
|---|---|
| Sources reachable | Europe PMC search + full text, PubMed E-utilities, OpenRouter: all HTTP 200 |
| Data ready | 500 papers, 0/560 failures, 100% CC BY, all required fields present, spot check 10/10 vs Europe PMC |
| Index | 17,029 passages; rebuild is idempotent |
| Retrieval (no LLM) | 10/10 expected papers retrieved, all at rank 1 |
| Unit tests | 45 passed |
| Round 1 evaluation (10 Dec) | 10/10 cases correct: 4 cited answers (all citations valid), 2 no-evidence → "not found", 2 off-topic → "not found", 2 personal-medical → refused locally. Expected paper retrieved in 3/4. Reference test (17 Dec, 4 research questions, same model): without BioLit 4 of 15 references matched a real record in Crossref; with BioLit 10 of 10 cited papers matched. Details and rating table: `eval/results/r1.md` |

**Model availability (10 Dec):** the free Gemma models are often rate-limited upstream, so most answers currently
come from the fallback `nvidia/nemotron-3-ultra-550b-a55b:free` (NVIDIA free endpoints may use prompts for training;
prompts contain only the question and CC BY passages). A question takes ~10–60 s. The free tier also has an
account-wide request limit; heavy use (e.g. the evaluation) can exhaust it for a while.

## Decisions to record in the decision log (differences from the proposal)

1. **LLM:** a free OpenRouter model replaces local Ollama + paid fallback. Questions and the retrieved passages are
   sent to OpenRouter and the model provider; the UI says so, and personal medical questions are blocked locally.
2. **PubMed E-utilities** is used to download full text (NCBI PMC `efetch`) and in the access check. Europe PMC
   remains the source of metadata and licence information.
3. **Corpus selection:** most-cited first. Consequence: 71% are review articles (good for overviews, fewer primary
   results), publication years 2005–2025. Shown in the UI.

## Privacy and safety

- Open, non-personal data only (CC BY papers). Author names appear only as citations.
- No user accounts. Round 2 logs each question to `logs/queries.jsonl` with a random per-browser session id only
  (no name, IP or account); the text of refused personal-medical questions is never stored. Flags go to
  `logs/flags.jsonl`. `logs/` is gitignored. No `user` field or identity is sent to OpenRouter.
- The key lives only in `.env` (gitignored). Chroma telemetry is turned off.
- Not a systematic review and not medical advice (shown in the app).

## Project layout

```
config.toml            query, sizes, models (no secrets)     app.py          Streamlit web app
biolit/                library code (see table above)         scripts/        command-line steps and gates
eval/                  test questions + results               tests/          pytest suite (+ CC BY fixture paper)
data/ (gitignored)     raw XML, papers.jsonl, manifest, reports, chroma index, LLM cache
```

## Round 2 to-do (due 13 Jan 2027)

- Scale `fetch_corpus.py --limit` to 3,000–5,000 papers (raise `target_papers` in `config.toml`).
- Automatic citation check (does each cited passage support its sentence?), query logging without identity,
  "flag wrong answer" button, ~50-question evaluation.
- The free tier allows only a limited number of requests per day: check the current limit on openrouter.ai
  before planning a 100+ call evaluation run.

## Licence and attribution

Corpus papers are CC BY; each answer links to the original. `tests/fixtures/PMC13746351.xml` is a CC BY article
("Surface modification of 3D-printed polycaprolactone scaffolds with silk fibroin for bone tissue engineering",
2026) used only as a parser test fixture.
