"""HTTP clients for the data sources: Europe PMC (corpus), PubMed E-utilities and OpenRouter (access checks)."""

from __future__ import annotations

import html
import re
import threading
import time
from typing import Iterator

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

EUROPEPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
OPENROUTER_MODELS = "https://openrouter.ai/api/v1/models"


class RateLimiter:
    """Thread-safe minimum interval between request starts."""

    def __init__(self, per_second: float):
        self.interval = 1.0 / per_second if per_second > 0 else 0.0
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            delay = self._next - now
            self._next = max(now, self._next) + self.interval
        if delay > 0:
            time.sleep(delay)


class Http:
    """requests.Session with timeouts, retries with backoff, and rate limiting."""

    def __init__(self, cfg: dict):
        h = cfg["http"]
        self.timeout = (h["connect_timeout_s"], h["read_timeout_s"])
        self.limiter = RateLimiter(h["max_requests_per_s"])
        retry = Retry(
            total=h["retries"],
            connect=h["retries"],
            read=h["retries"],
            status=h["retries"],
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            respect_retry_after_header=True,
        )
        self.session = requests.Session()
        self.session.headers["User-Agent"] = h["user_agent"]
        adapter = HTTPAdapter(max_retries=retry, pool_connections=16, pool_maxsize=16)
        self.session.mount("https://", adapter)

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        self.limiter.wait()
        return self.session.get(url, params=params, timeout=self.timeout)


def clean_text(value: str | None) -> str:
    """Unescape HTML entities, drop inline tags such as <i>, collapse whitespace."""
    if not value:
        return ""
    text = html.unescape(html.unescape(value))
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def build_query(cfg: dict) -> str:
    query = cfg["corpus"]["query"]
    if cfg["corpus"].get("sort_cited"):
        query += " sort_cited:y"
    return query


class EuropePMC:
    def __init__(self, http: Http):
        self.http = http

    def search(self, query: str, page_size: int = 100, cursor: str = "*", result_type: str = "core") -> dict:
        resp = self.http.get(
            f"{EUROPEPMC}/search",
            params={
                "query": query,
                "format": "json",
                "pageSize": page_size,
                "cursorMark": cursor,
                "resultType": result_type,
            },
        )
        resp.raise_for_status()
        return resp.json()

    def iter_search(self, query: str, page_size: int = 100, max_records: int | None = None) -> Iterator[dict]:
        cursor, seen = "*", 0
        while True:
            data = self.search(query, page_size=page_size, cursor=cursor)
            results = data.get("resultList", {}).get("result", [])
            for rec in results:
                yield rec
                seen += 1
                if max_records is not None and seen >= max_records:
                    return
            nxt = data.get("nextCursorMark")
            if not results or not nxt or nxt == cursor:
                return
            cursor = nxt

    def fulltext_xml(self, pmcid: str) -> bytes:
        resp = self.http.get(f"{EUROPEPMC}/{pmcid}/fullTextXML")
        resp.raise_for_status()
        return resp.content


def pub_types(rec: dict) -> list[str]:
    raw = (rec.get("pubTypeList") or {}).get("pubType") or []
    if isinstance(raw, str):
        raw = [raw]
    return [str(t) for t in raw]


def is_excluded_type(rec: dict, excluded: list[str]) -> str | None:
    """Return the matching excluded publication type, or None."""
    for t in pub_types(rec):
        low = t.lower()
        for bad in excluded:
            if bad in low:
                return t
    return None


def record_to_meta(rec: dict) -> dict:
    """Normalise a Europe PMC `core` search record to BioLit metadata."""
    journal = ((rec.get("journalInfo") or {}).get("journal") or {}).get("title") or rec.get("journalTitle") or ""
    year = rec.get("pubYear")
    pmcid = rec.get("pmcid") or ""
    return {
        "pmcid": pmcid,
        "pmid": rec.get("pmid") or "",
        "doi": rec.get("doi") or "",
        "title": clean_text(rec.get("title")).rstrip("."),
        "authors": clean_text(rec.get("authorString")),
        "journal": clean_text(journal),
        "year": int(year) if str(year or "").isdigit() else None,
        "license": (rec.get("license") or "").lower(),
        "cited_by": int(rec.get("citedByCount") or 0),
        "pub_types": pub_types(rec),
        "url": f"https://europepmc.org/article/PMC/{pmcid}" if pmcid else "",
        "abstract_api": clean_text(rec.get("abstractText")),
    }


PMC_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def pmc_efetch(http: Http, pmcids: list[str]) -> dict[str, bytes]:
    """Batch-download full-text JATS for open-access PMC articles via NCBI E-utilities.

    Much faster than Europe PMC's one-paper-per-call endpoint. Returns {PMCID: article XML bytes};
    articles missing from the response are simply absent (caller falls back to Europe PMC).
    """
    from lxml import etree

    ids = ",".join(p.removeprefix("PMC") for p in pmcids)
    resp = http.get(PMC_EFETCH, params={"db": "pmc", "retmode": "xml", "id": ids, "tool": "biolit"})
    resp.raise_for_status()
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, recover=True, huge_tree=True)
    root = etree.fromstring(resp.content, parser)
    out: dict[str, bytes] = {}
    if root is None:
        return out
    for art in root.iter("article"):
        found = None
        for aid in art.iter("article-id"):
            kind, val = aid.get("pub-id-type"), (aid.text or "").strip()
            if kind == "pmcid" and val:
                found = val if val.startswith("PMC") else f"PMC{val}"
            elif kind == "pmc" and val and not found:
                found = f"PMC{val}"
        if found:
            out[found] = etree.tostring(art, encoding="utf-8")
    return out


def pubmed_esearch(http: Http, term: str, db: str = "pmc") -> dict:
    resp = http.get(PUBMED_ESEARCH, params={"db": db, "term": term, "retmode": "json", "retmax": 1})
    resp.raise_for_status()
    return resp.json()


def openrouter_models(http: Http) -> list[dict]:
    resp = http.get(OPENROUTER_MODELS)
    resp.raise_for_status()
    return resp.json().get("data", [])
