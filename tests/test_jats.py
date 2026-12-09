"""JATS parser: keeps title/abstract/body sections, drops back matter, never resolves entities."""

from biolit.jats import JatsError, parse_jats

import pytest


def test_parses_title_abstract_and_sections(sample_xml):
    p = parse_jats(sample_xml)
    assert p["title"].startswith("Surface modification of 3D-printed polycaprolactone scaffolds")
    assert "silk fibroin" in p["abstract"]
    titles = [s["title"] for s in p["sections"]]
    assert "Results" in titles and "Discussion" in titles
    assert any(t.startswith("Materials and methods > ") for t in titles)  # nested sections keep their path
    assert p["body_words"] > 1500


def test_drops_back_matter_and_citation_markers(sample_xml):
    p = parse_jats(sample_xml)
    body = " ".join(s["text"] for s in p["sections"])
    titles = " ".join(s["title"] for s in p["sections"]).lower()
    assert "reference" not in titles and "acknowledg" not in titles and "conflict" not in titles
    assert "[]" not in body and "()" not in body
    assert "3D-printed" in body or "3D printing" in body
    assert "‐" not in body  # unicode hyphens normalised


def test_entities_are_not_resolved():
    xml = b"""<?xml version="1.0"?>
<!DOCTYPE article [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front>
<body><sec><title>Intro</title><p>Hello &xxe; world</p></sec></body></article>"""
    p = parse_jats(xml)
    assert "root:" not in p["sections"][0]["text"]


def test_missing_body_raises():
    with pytest.raises(JatsError):
        parse_jats(b"<article><front/></article>")


def test_skips_non_scientific_sections():
    xml = b"""<article><body>
<sec><title>Introduction</title><p>Scaffolds matter.</p></sec>
<sec><title>Author Contributions</title><p>AB wrote it.</p></sec>
<sec><title>Data Availability Statement</title><p>On request.</p></sec>
<sec><title>Results</title><p>Cells grew <xref ref-type="bibr">[12]</xref>.</p><table-wrap><table><tr><td>99</td></tr></table></table-wrap></sec>
</body></article>"""
    p = parse_jats(xml)
    assert [s["title"] for s in p["sections"]] == ["Introduction", "Results"]
    assert p["sections"][1]["text"] == "Cells grew."
