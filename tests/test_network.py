"""Live smoke tests (opt-in: `pytest --run-network`). Re-run before each evaluation."""

import pytest

from biolit.sources import EuropePMC, Http, build_query, openrouter_models

pytestmark = pytest.mark.network


def test_europepmc_query_has_enough_cc_by_papers(cfg):
    data = EuropePMC(Http(cfg)).search(build_query(cfg), page_size=3)
    assert int(data["hitCount"]) >= cfg["corpus"]["target_papers"]
    assert all(r.get("license", "").lower() == "cc by" for r in data["resultList"]["result"])


def test_configured_free_models_still_listed(cfg):
    ids = {m["id"] for m in openrouter_models(Http(cfg))}
    assert all(m in ids for m in cfg["llm"]["models"]), "update [llm].models in config.toml"
