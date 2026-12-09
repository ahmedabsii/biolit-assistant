"""Configuration: config.toml for settings, .env for the OpenRouter key."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.toml"
DATA_DIR = ROOT / "data"


class MissingKeyError(RuntimeError):
    """Raised when the OpenRouter key is needed but not configured."""


def load_config(path: Path | None = None) -> dict:
    with open(path or CONFIG_PATH, "rb") as fh:
        return tomllib.load(fh)


def data_path(*parts: str) -> Path:
    """Path inside data/ (created on demand for directories)."""
    return DATA_DIR.joinpath(*parts)


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def openrouter_key(env_file: Path | None = None) -> str:
    """Return OPENROUTER_API_KEY from the environment or .env; fail loudly if missing.

    Failing here matters: the openai SDK would otherwise silently fall back to OPENAI_API_KEY.
    """
    env_file = env_file or (ROOT / ".env")
    if env_file.exists():
        from dotenv import load_dotenv  # imported lazily: only the LLM step needs it

        load_dotenv(env_file, override=False)
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise MissingKeyError(
            "OPENROUTER_API_KEY is not set. Copy .env.example to .env and paste your OpenRouter key "
            "(https://openrouter.ai/keys). The key must never be committed."
        )
    return key
