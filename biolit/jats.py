"""Parse Europe PMC full-text JATS XML into title, abstract and body sections.

Downloaded XML is untrusted: the parser never resolves entities or touches the network.
Back matter (references, acknowledgements, conflicts, contributions), tables and figures are dropped.
"""

from __future__ import annotations

import re

from lxml import etree

from biolit.sources import clean_text

_PARSER = etree.XMLParser(
    resolve_entities=False, no_network=True, load_dtd=False, recover=True, remove_comments=True, huge_tree=False
)

# Elements removed before text extraction. xref = inline citation markers like "[12]".
_DROP = ["table-wrap", "table", "fig", "fig-group", "disp-formula", "inline-formula", "xref",
         "supplementary-material", "media", "graphic", "inline-graphic", "fn-group", "ref-list"]

# Body sections that carry no scientific content.
_SKIP_SECTION = re.compile(
    r"(acknowledg|conflict|competing interest|author contribution|funding|data availability|"
    r"availability of data|supplementary|abbreviation|ethics (approval|statement)|consent for publication|"
    r"declaration|disclosure|orcid)",
    re.I,
)


class JatsError(ValueError):
    pass


_HYPHENS = str.maketrans({"‐": "-", "‑": "-", "‒": "-", "­": ""})


def _text(el) -> str:
    # inline markup (<italic>, <sup>…) is part of the text flow, so join without separators
    text = clean_text("".join(el.itertext()).translate(_HYPHENS))
    # tidy artefacts left by removed citation markers: "( )", "[ , ]", " ,"
    text = re.sub(r"[\(\[]\s*[,;–\-\s]*[\)\]]", "", text)
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _section_title(sec) -> str:
    t = sec.find("title")
    return _text(t) if t is not None else ""


def _walk(sec, path: list[str], out: list[dict]) -> None:
    title = _section_title(sec)
    if title and _SKIP_SECTION.search(title):
        return
    if (sec.get("sec-type") or "").lower() in {"supplementary-material", "data-availability", "coi-statement"}:
        return
    here = path + [title] if title else path
    paras = [_text(p) for p in sec.findall("p")]
    paras = [p for p in paras if p]
    if paras:
        out.append({"title": " > ".join(here) or "Body", "text": "\n".join(paras)})
    for child in sec.findall("sec"):
        _walk(child, here, out)


def parse_jats(xml: bytes) -> dict:
    try:
        root = etree.fromstring(xml, _PARSER)
    except etree.XMLSyntaxError as exc:  # pragma: no cover - recover=True rarely raises
        raise JatsError(f"invalid XML: {exc}") from exc
    if root is None:
        raise JatsError("empty XML")
    etree.strip_elements(root, *_DROP, with_tail=False)
    # block-level elements nested in a paragraph (lists, labels) need a separator after them
    for el in root.iter("list-item", "label", "title", "caption", "def-item", "term"):
        el.tail = " " + (el.tail or "")

    meta = root.find(".//front/article-meta")
    title_el = meta.find("title-group/article-title") if meta is not None else None
    title = _text(title_el) if title_el is not None else ""

    abstract = ""
    if meta is not None:
        abstracts = meta.findall("abstract")
        main = [a for a in abstracts if not a.get("abstract-type")] or abstracts
        if main:
            # structured abstracts: keep each heading/paragraph as its own piece so words don't merge
            blocks = [_text(el) for el in main[0].iter("title", "p")]
            blocks = [b for b in blocks if b]
            abstract = " ".join(blocks) if blocks else _text(main[0])

    body = root.find(".//body")
    if body is None:
        raise JatsError("no <body> in full text")
    sections: list[dict] = []
    loose = [_text(p) for p in body.findall("p")]
    loose = [p for p in loose if p]
    if loose:
        sections.append({"title": "Body", "text": "\n".join(loose)})
    for sec in body.findall("sec"):
        _walk(sec, [], sections)

    body_words = sum(len(s["text"].split()) for s in sections)
    return {"title": title, "abstract": abstract, "sections": sections, "body_words": body_words}
