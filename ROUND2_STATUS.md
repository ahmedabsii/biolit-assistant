# Round 2: where we stopped (10 Dec 2026, ~03:20)

Round 1 is frozen: folder `/data/projects/biolit-round1` (see its `ROUND1.md`) and git tag `round-1` on GitHub.

## Done
- [x] Code (local commits, **not pushed yet**): 4,000-paper config, max 2 passages per paper,
      automatic citation check (`biolit/citecheck.py`), anonymous query log + "flag wrong answer" (`biolit/qlog.py`,
      `app.py`), guard fixes, 50-question set (`eval/questions_r2.yaml`), `run_eval.py --round 2`. 62 tests pass.
- [x] Corpus: 4,000 papers downloaded and cleaned; data gate PASS (`data/reports/data_report.md`).

## Stopped here
- [ ] **Index build interrupted at 16,384 / 123,210 passages** (collection `biolit` in `data/chroma`).
      Rerunning resumes: passages already stored are skipped.
      Reason it was slow: GPU held at 300 MHz by the system's software power/thermal cap (`nvidia-smi -q -d PERFORMANCE`
      showed "SW Power Cap" and "SW Thermal Slowdown" active), ~2 min per 2,048 passages.

## Next steps, in order
1. Check the GPU runs at full clock: `nvidia-smi --query-gpu=clocks.sm,power.draw --format=csv` (should be well above 300 MHz under load).
2. Resume the index:
   ```bash
   uv run python scripts/build_index.py      # continues; expect 123,210 passages at the end
   ```
3. Retrieval check (no LLM): `uv run python scripts/retrieval_check.py --file eval/questions_r2.yaml`
   (25 paper-based questions) and `uv run python scripts/retrieval_check.py` (Round 1 set, should stay high).
4. Live app test: `uv run streamlit run app.py`. Check the citation-check panel, the flag button, and that
   `logs/queries.jsonl` / `logs/flags.jsonl` are written (refused medical question text must be `null`).
5. Evaluation, day 1 (free tier = 50 requests/day): `uv run python scripts/run_eval.py --round 2 --no-baseline`.
   Day 2: `uv run python scripts/run_eval.py --round 2` (cached answers are reused; only baselines and failures call the API).
6. Update README "Current results", then push `main` to GitHub.
7. Team: two members fill the Human rating tables in `eval/results/r1.md` and `r2.md`.

Open decision: buy OpenRouter's one-time 10 credits (raises free-model limit to 1,000 requests/day)?
