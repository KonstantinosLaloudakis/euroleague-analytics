"""About page: a contents list that links to every section, with back links."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "docs" / "about.html").read_text(encoding="utf-8")


def _sections():
    return re.findall(r'<div class="about-section" id="([^"]*)"[^>]*>\s*<h3[^>]*>(.*?)</h3>', HTML, re.S)


def test_every_section_has_id():
    secs = _sections()
    assert len(secs) == HTML.count('<div class="about-section"') >= 14
    ids = [i for i, _ in secs]
    assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", i) for i in ids), ids
    assert len(set(ids)) == len(ids)


def test_toc_links_match_sections():
    m = re.search(r'<nav class="about-toc"[^>]*>(.*?)</nav>', HTML, re.S)
    assert m, "missing nav.about-toc"
    links = re.findall(r'href="#([^"]+)"', m.group(1))
    assert links == [i for i, _ in _sections()]


def test_every_section_has_back_link():
    assert HTML.count('class="about-back"') == len(_sections())
    assert HTML.count('href="#about-contents"') >= len(_sections())
    assert 'id="about-contents"' in HTML
