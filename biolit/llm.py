"""OpenRouter client (OpenAI-compatible API) for free models.

- Key comes only from OPENROUTER_API_KEY (.env); missing key -> MissingKeyError (no silent fallback).
- Models are tried in config order; 404 (model removed), 429 (rate limit) after retries, 5xx and
  empty/errored 200 responses move on to the next model.
- Calls are paced (max_requests_per_min) and every successful response is cached in
  data/llm_cache.jsonl, so reruns and evaluations do not spend the free daily quota.
- No `user` field or identity is sent.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from biolit.config import data_path, ensure_dir, openrouter_key


class LLMError(RuntimeError):
    pass


class DailyLimitError(LLMError):
    """The account's free requests for today are used up: no model will answer until the reset."""


@dataclass
class LLMResult:
    text: str
    model: str
    cached: bool
    finish_reason: str | None = None


class ResponseCache:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._data: dict[str, dict] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self._data[row["key"]] = row

    @staticmethod
    def key(model: str, messages: list[dict], params: dict) -> str:
        blob = json.dumps({"model": model, "messages": messages, "params": params}, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def get(self, key: str) -> dict | None:
        return self._data.get(key)

    def put(self, key: str, row: dict) -> None:
        row = {"key": key, **row}
        with self._lock:
            self._data[key] = row
            ensure_dir(self.path.parent)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class OpenRouterLLM:
    def __init__(self, cfg: dict, client=None, cache_path: Path | None = None):
        self.cfg = cfg["llm"]
        self.models: list[str] = list(self.cfg["models"])
        self.params = {"temperature": self.cfg["temperature"], "max_tokens": self.cfg["max_tokens"]}
        # Reasoning models otherwise spend the whole token budget "thinking" and return empty content.
        self.extra_body = {"reasoning": {"enabled": False}}
        self.cache = ResponseCache(cache_path or data_path("llm_cache.jsonl"))
        self._client = client
        self._interval = 60.0 / max(self.cfg["max_requests_per_min"], 1)
        self._last = 0.0
        self._lock = threading.Lock()
        self._busy_until: dict[str, float] = {}
        self.calls = 0  # live API calls made (not cache hits)

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(base_url=self.cfg["base_url"], api_key=openrouter_key(), max_retries=0,
                                  timeout=self.cfg.get("timeout_s", 75))
        return self._client

    def _pace(self) -> None:
        with self._lock:
            wait = self._last + self._interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def chat(self, messages: list[dict], use_cache: bool = True) -> LLMResult:
        errors: list[str] = []
        if use_cache:  # a saved answer from any configured model beats a new call
            for model in self.models:
                if hit := self.cache.get(self.cache.key(model, messages, self.params)):
                    return LLMResult(hit["text"], hit["model"], True, hit.get("finish_reason"))
        now = time.monotonic()
        free = [m for m in self.models if self._busy_until.get(m, 0) <= now]
        for model in self.models:
            key = self.cache.key(model, messages, self.params)
            if model not in (free or self.models):  # recently rate-limited; if all are, try them anyway
                errors.append(f"{model}: skipped, rate limited moments ago")
                continue
            for attempt in range(self.cfg["max_retries_per_model"]):
                try:
                    text, finish = self._call(model, messages)
                except _Retry as r:
                    errors.append(f"{model}: {r}")
                    time.sleep(min(r.wait, 30))
                    continue
                except _NextModel as n:
                    errors.append(f"{model}: {n}")
                    break
                self.cache.put(key, {"model": model, "text": text, "finish_reason": finish,
                                     "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                return LLMResult(text, model, False, finish)
        raise LLMError("All configured models failed: " + " | ".join(errors[-6:]))

    def _call(self, model: str, messages: list[dict]) -> tuple[str, str | None]:
        import openai

        self._pace()
        self.calls += 1
        try:
            extra, params = self.extra_body, self.params
            if model in self.cfg.get("reasoning_models", []):
                extra = {"reasoning": {"effort": "low", "exclude": True}}
                params = {**params, "max_tokens": params["max_tokens"] * 3}
            resp = self.client.chat.completions.create(model=model, messages=messages, extra_body=extra, **params)
        except openai.RateLimitError as exc:
            if "per-day" in str(exc):
                raise DailyLimitError("the free AI requests for today are used up. They reset at 00:00 UTC.") from exc
            self._busy_until[model] = time.monotonic() + self.cfg.get("cooldown_s", 0)
            # Free models are usually limited upstream for minutes: waiting rarely helps, the next model does.
            raise _NextModel(f"429 rate limited (retry after {_retry_after(exc)}s)") from exc
        except openai.NotFoundError as exc:
            raise _NextModel(f"404 model unavailable: {exc}") from exc
        except openai.AuthenticationError as exc:
            raise LLMError(f"OpenRouter rejected the API key (401): check OPENROUTER_API_KEY in .env") from exc
        except openai.PermissionDeniedError as exc:
            raise _NextModel(f"403 {exc}") from exc
        except openai.APIStatusError as exc:
            if exc.status_code >= 500 or exc.status_code == 408:
                raise _Retry(f"{exc.status_code} server error", 5) from exc
            raise _NextModel(f"{exc.status_code}: {exc}") from exc
        except (openai.APIConnectionError, openai.APITimeoutError) as exc:
            raise _Retry(f"connection error: {exc}", 5) from exc

        # OpenRouter can return errors inside an HTTP 200 body.
        extra = getattr(resp, "model_extra", None) or {}
        err = getattr(resp, "error", None) or extra.get("error")
        if err:
            raise _NextModel(f"error in 200 response: {err}")
        if not resp.choices:
            raise _Retry("empty choices", 3)
        choice = resp.choices[0]
        cerr = (getattr(choice, "model_extra", None) or {}).get("error")
        if cerr:
            raise _NextModel(f"choice error: {cerr}")
        text = (choice.message.content or "").strip() if choice.message else ""
        if not text:
            raise _Retry(f"empty content (finish_reason={choice.finish_reason})", 3)
        return text, choice.finish_reason


class _Retry(Exception):
    def __init__(self, msg: str, wait: float):
        super().__init__(msg)
        self.wait = wait


class _NextModel(Exception):
    pass


def _retry_after(exc) -> float:
    try:
        return float(exc.response.headers.get("retry-after", 10))
    except Exception:  # noqa: BLE001
        return 10.0
