"""Query and feedback logs (Round 2). JSON lines in logs/ (gitignored). No names, IPs or accounts:
only a random per-browser session id. Text of refused personal-medical questions is never stored."""

from __future__ import annotations

import datetime as dt
import json
import threading
from pathlib import Path

from biolit.config import ROOT

LOG_DIR = ROOT / "logs"
_lock = threading.Lock()


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _append(path: Path, row: dict) -> None:
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def log_query(answer, session: str, answer_id: str, latency_s: float, log_dir: Path | None = None) -> dict:
    row = {
        "ts": _now(),
        "session": session,
        "answer_id": answer_id,
        "status": answer.status,
        "question": None if answer.status == "refused" else answer.question,
        "model": answer.model,
        "cached": answer.cached,
        "retrieved": [s.pmcid for s in answer.retrieved],
        "cited": [s.pmcid for s in answer.sources],
        "support": answer.support,
        "flags": answer.flags,
        "latency_s": round(latency_s, 2),
    }
    _append((log_dir or LOG_DIR) / "queries.jsonl", row)
    return row


def log_flag(answer, session: str, answer_id: str, reason: str, comment: str = "",
             log_dir: Path | None = None) -> dict:
    row = {
        "ts": _now(),
        "session": session,
        "answer_id": answer_id,
        "reason": reason,
        "comment": comment.strip()[:1000],
        "question": answer.question,
        "answer": answer.text,
        "cited": [s.pmcid for s in answer.sources],
        "model": answer.model,
    }
    _append((log_dir or LOG_DIR) / "flags.jsonl", row)
    return row
