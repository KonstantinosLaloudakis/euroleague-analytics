import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGES = sorted(DOCS.glob("*.html"))
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def test_every_page_has_one_page_head_inside_main():
    for p in PAGES:
        html = p.read_text(encoding="utf-8")
        assert html.count('class="page-head"') == 1, p.name
        main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)
        head = re.search(r'<header class="page-head">(.*?)</header>', main, re.S)
        assert head, p.name
        assert len(re.findall(r"<h1[\s>]", head.group(1))) == 1, p.name
        assert len(re.findall(r"<h1[\s>]", html)) == 1, p.name


def test_no_emoji_in_titles():
    for p in PAGES:
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", p.read_text(encoding="utf-8"), re.S).group(1)
        assert not EMOJI.search(h1), p.name


def test_js_titles_have_no_emoji():
    assert '\\u{1F3C6} Playoff Bracket' not in (DOCS / "playoffs.js").read_text(encoding="utf-8")
    assert not EMOJI.search(re.search(r"chase-title'\)\.textContent = `([^`]*)`",
                                      (DOCS / "title-race.js").read_text(encoding="utf-8")).group(1))


def test_no_old_header_markup():
    for p in PAGES:
        html = p.read_text(encoding="utf-8")
        for old in ("<header>", 'class="page-header"', 'class="lineups-header"', 'class="lineups-title"',
                    'class="chase-header"', 'class="chase-title'):
            assert old not in html, f"{p.name}: {old}"
    assert "<h1" not in (DOCS / "series.js").read_text(encoding="utf-8")
