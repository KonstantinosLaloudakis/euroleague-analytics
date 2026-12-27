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


def _groups():
    toc = re.search(r'<nav class="about-toc"[^>]*>(.*?)</nav>', HTML, re.S).group(1)
    out = []
    for name, count, links in re.findall(r'<details class="toc-group" open>\s*<summary>(.*?) <span class="toc-count">(\d+)</span></summary>(.*?)</details>', toc, re.S):
        out.append((name, int(count), re.findall(r'href="#([^"]+)"', links)))
    return out


def test_contents_come_in_groups_that_say_how_many():
    """Open in the file, so that everything shows without scripts; phones fold them."""
    groups = _groups()
    menu = re.findall(r"^    { label: '([^']+)', links", (Path(__file__).resolve().parent.parent / "docs" / "nav.js").read_text(encoding="utf-8"), re.M)
    assert menu and [g[0] for g in groups] == ["About this site", "Ratings and forecasts"] + menu
    assert sum((g[2] for g in groups), []) == [i for i, _ in _sections()]
    after = HTML.split("</nav>")[2].split("</script>")[0]
    assert "matchMedia('(max-width: 640px)').matches" in after and "querySelectorAll('.toc-group')" in after and "open = false" in after
    for name, count, links in groups:
        assert count == len(links), name


def test_the_page_names_each_group_above_its_sections():
    marks = re.findall(r'<h2 class="about-group">(.*?)</h2>|<div class="about-section" id="([^"]+)"', HTML)
    seen = {}
    for group, section in marks:
        if group:
            seen[group] = here = []
        else:
            here.append(section)
    assert seen == {name: links for name, _, links in _groups()}


def test_every_page_is_folded_under_its_name():
    pages = HTML.split('id="dashboard-pages"')[1].split("</ul>")[0]
    entries = re.findall(r'<li><details><summary><span class="metric-name">([^<]+)</span></summary>(.+)</details></li>', pages)
    assert len(entries) == pages.count("<li>") >= 31
    assert all(len(text) > 60 for _, text in entries)
