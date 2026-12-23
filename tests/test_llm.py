"""OpenRouter client with a fake OpenAI client: fallback on 404, cache avoids calls, missing key fails loudly."""

import os
from types import SimpleNamespace

import httpx
import openai
import pytest

from biolit.config import MissingKeyError, openrouter_key
from biolit.llm import LLMError, OpenRouterLLM

CFG = {"llm": {"base_url": "https://openrouter.ai/api/v1", "models": ["a/one:free", "b/two:free"],
               "temperature": 0, "max_tokens": 100, "max_requests_per_min": 6000, "max_retries_per_model": 2}}


def ok_response(text="Answer [S1].", finish="stop"):
    choice = SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish, model_extra={})
    return SimpleNamespace(choices=[choice], model_extra={})


def status_error(cls, code):
    req = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    return cls(f"HTTP {code}", response=httpx.Response(code, request=req, headers={"retry-after": "0"}), body=None)


class FakeClient:
    def __init__(self, behaviour):
        self.behaviour = behaviour  # model id -> list of responses/exceptions, consumed in order
        self.seen = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, model, messages, **params):
        self.seen.append(model)
        item = self.behaviour[model].pop(0)
        if isinstance(item, Exception):
            raise item
        return item


MSGS = [{"role": "user", "content": "hi"}]


def test_falls_back_when_model_removed(tmp_path):
    fake = FakeClient({"a/one:free": [status_error(openai.NotFoundError, 404)], "b/two:free": [ok_response()]})
    llm = OpenRouterLLM(CFG, client=fake, cache_path=tmp_path / "c.jsonl")
    res = llm.chat(MSGS)
    assert res.model == "b/two:free" and res.text == "Answer [S1]." and not res.cached
    assert fake.seen == ["a/one:free", "b/two:free"]


def test_rate_limit_moves_to_next_model_immediately(tmp_path):
    fake = FakeClient({"a/one:free": [status_error(openai.RateLimitError, 429)], "b/two:free": [ok_response("ok")]})
    res = OpenRouterLLM(CFG, client=fake, cache_path=tmp_path / "c.jsonl").chat(MSGS)
    assert res.text == "ok" and fake.seen == ["a/one:free", "b/two:free"]


def test_server_error_retried_on_same_model(tmp_path, monkeypatch):
    monkeypatch.setattr("biolit.llm.time.sleep", lambda s: None)
    fake = FakeClient({"a/one:free": [status_error(openai.InternalServerError, 502), ok_response("ok")]})
    res = OpenRouterLLM(CFG, client=fake, cache_path=tmp_path / "c.jsonl").chat(MSGS)
    assert res.text == "ok" and fake.seen == ["a/one:free", "a/one:free"]


def test_cache_hit_makes_no_call(tmp_path):
    path = tmp_path / "c.jsonl"
    first = FakeClient({"a/one:free": [ok_response("cached text")]})
    OpenRouterLLM(CFG, client=first, cache_path=path).chat(MSGS)
    second = FakeClient({"a/one:free": [], "b/two:free": []})
    llm = OpenRouterLLM(CFG, client=second, cache_path=path)
    res = llm.chat(MSGS)
    assert res.cached and res.text == "cached text" and second.seen == [] and llm.calls == 0


def test_empty_content_is_not_accepted(tmp_path):
    fake = FakeClient({"a/one:free": [ok_response(""), ok_response("")], "b/two:free": [ok_response("fine")]})
    res = OpenRouterLLM(CFG, client=fake, cache_path=tmp_path / "c.jsonl").chat(MSGS)
    assert res.text == "fine" and res.model == "b/two:free"


def test_all_models_failing_raises(tmp_path):
    fake = FakeClient({"a/one:free": [status_error(openai.NotFoundError, 404)],
                       "b/two:free": [status_error(openai.NotFoundError, 404)]})
    with pytest.raises(LLMError):
        OpenRouterLLM(CFG, client=fake, cache_path=tmp_path / "c.jsonl").chat(MSGS)


def test_missing_key_fails_loudly(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(MissingKeyError):
        openrouter_key(env_file=tmp_path / ".env")  # no such file
    empty = tmp_path / "empty.env"
    empty.write_text("OPENROUTER_API_KEY=\n")
    with pytest.raises(MissingKeyError):
        openrouter_key(env_file=empty)


def test_key_read_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("OPENROUTER_API_KEY=dummy-test-value\n")
    try:
        assert openrouter_key(env_file=env) == "dummy-test-value"
    finally:
        os.environ.pop("OPENROUTER_API_KEY", None)


def test_rate_limited_model_is_skipped_during_cooldown(tmp_path):
    cfg = {"llm": {**CFG["llm"], "cooldown_s": 60}}
    fake = FakeClient({"a/one:free": [status_error(openai.RateLimitError, 429)],
                       "b/two:free": [ok_response("ok"), ok_response("ok2")]})
    llm = OpenRouterLLM(cfg, client=fake, cache_path=tmp_path / "c.jsonl")
    llm.chat(MSGS)
    assert llm.chat([{"role": "user", "content": "another"}]).text == "ok2"
    assert fake.seen == ["a/one:free", "b/two:free", "b/two:free"]


def test_saved_answer_of_a_fallback_model_is_reused(tmp_path):
    path = tmp_path / "c.jsonl"
    fake = FakeClient({"a/one:free": [status_error(openai.RateLimitError, 429)], "b/two:free": [ok_response("saved")]})
    OpenRouterLLM(CFG, client=fake, cache_path=path).chat(MSGS)
    again = FakeClient({})
    res = OpenRouterLLM(CFG, client=again, cache_path=path).chat(MSGS)
    assert res.text == "saved" and res.cached and again.seen == []
