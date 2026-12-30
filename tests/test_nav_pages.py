import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGES = sorted(DOCS.glob("*.html"))
PLACEHOLDER = re.compile(
    r'<nav class="site-nav" id="site-nav" aria-label="Main"></nav>\s*<script src="names.js"></script>\s*<script src="nav.js"></script>'
)


def test_every_page_uses_shared_nav():
    assert PAGES
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        assert len(PLACEHOLDER.findall(text)) == 1, p.name


def test_no_inline_nav_left():
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        for bad in ("nav-more-dropdown", "nav-toggle", 'class="nav-link'):
            assert bad not in text, f"{p.name}: {bad}"


def test_nav_targets_exist():
    js = (DOCS / "nav.js").read_text(encoding="utf-8")
    hrefs = re.findall(r"""href:\s*['"]([^'"]+\.html)['"]""", js)
    assert hrefs
    for h in hrefs:
        assert (DOCS / h).exists(), h


def _links():
    js = (DOCS / "nav.js").read_text(encoding="utf-8")
    return re.findall(r"\{ href: '([^']+)', text: '([^']+)',\s*desc: '([^']+)',\s*words: '([^']+)' \}", js)


def test_every_page_is_in_the_menu_with_a_description():
    links = _links()
    assert len(links) == len({h for h, *_ in links}) == 39
    assert {h for h, *_ in links} | {"about.html"} == {p.name for p in PAGES}
    assert all(len(desc) <= 50 for _, _, desc, _ in links)


def test_pages_are_called_what_the_menu_calls_them():
    """The tab title starts with the menu's name and the page's heading is that name (or holds it: '2026-27 MVP Race')."""
    for href, text, _, _ in _links():
        html = (DOCS / href).read_text(encoding="utf-8")
        title = re.search(r"<title>([^<]*)</title>", html).group(1)
        assert text in title or href == "index.html", (href, title)
        og = re.search(r'property="og:title" content="([^"]*)"', html)
        assert not og or text in og.group(1) or href == "index.html", (href, og.group(1))
        h1 = re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1)).strip()
        assert text in h1 or href == "index.html", (href, h1)
