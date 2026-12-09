"""Shared pytest setup. Live-internet tests are opt-in: `pytest --run-network`."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).parent / "fixtures"


def pytest_addoption(parser):
    parser.addoption("--run-network", action="store_true", help="run tests that call live APIs")


def pytest_configure(config):
    config.addinivalue_line("markers", "network: calls live APIs (Europe PMC, OpenRouter)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-network"):
        return
    skip = pytest.mark.skip(reason="live API test: use --run-network")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def sample_xml() -> bytes:
    return (FIXTURES / "PMC13746351.xml").read_bytes()


@pytest.fixture
def cfg():
    from biolit.config import load_config

    return load_config()
