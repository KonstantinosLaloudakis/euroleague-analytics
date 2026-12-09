"""Pages wire in the shared scroll-hint helper (docs/scroll-hint.js)."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
SHARED = {"constants.js", "nav.js", "scroll-hint.js", "names.js", "player-links.js",
          "team-logos.js", "error-state.js"}
HELPER_TAG = '<script src="scroll-hint.js"></script>'


def read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def page_sources(html_name):
    html = read(html_name)
    parts = [html]
    for src in re.findall(r'<script[^>]+src="([^"?]+)', html):
        if "/" not in src and src not in SHARED and (DOCS / src).exists():
            parts.append(read(src))
    return "\n".join(parts)


def test_pages_using_scrollers_load_helper():
    missing = []
    for page in sorted(DOCS.glob("*.html")):
        text = page_sources(page.name)
        if ("scroll-x" in text or "tab-bar" in text) and HELPER_TAG not in read(page.name):
            missing.append(page.name)
    assert not missing, missing


def test_sticky_counts():
    assert 'class="standings-tbl" data-sticky-cols="2"' in read("season.js")
    gc = read("game-control.html")
    assert re.search(r'<table[^>]*id="leaderboard"[^>]*data-sticky-cols="2"|<table[^>]*data-sticky-cols="2"[^>]*id="leaderboard"', gc)
    p = read("players.js")
    assert 'class="mvp-race-tbl" data-sticky-cols="2"' in p
    assert p.count('class="leaderboard-tbl" data-sticky-cols="2"') == 2
    f = read("finder.js")
    assert re.search(r"tableHtml\(head, body, st\.sorted\.length, 'data-sticky-cols=\"2\"'\)", f)
    assert re.search(r"tableHtml\(head, body, st\.groups\.length, 'data-sticky-cols=\"1\"'\)", f)
    assert '<table class="stat-table" data-sticky-cols="1">' in read("player.js")
    assert 'class="box-score-tbl" data-sticky-cols="1"' in read("recap.js")


def test_lineups_not_pinned():
    assert "data-sticky-cols" not in read("lineups.js")


def test_recap_old_fade_removed():
    assert "has-scroll" not in read("recap.js")
    assert "has-scroll" not in read("recap.html")


def _rule_body(css, selector):
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


def test_cards_do_not_scroll():
    assert "overflow-x" not in _rule_body(read("lineups.html"), ".lineups-card")
    assert "overflow-x" not in _rule_body(read("title-race.html"), ".chase-table-card")
    assert "overflow-x" not in _rule_body(read("pace.html"), ".table-wrap")


def test_no_inline_overflow_divs():
    pat = re.compile(r'<div[^>]*style="[^"]*overflow-x\s*:\s*auto')
    bad = [p.name for p in DOCS.glob("*") if p.suffix in (".html", ".js")
           and p.name != "scroll-hint.js" and pat.search(p.read_text(encoding="utf-8"))]
    assert not bad, bad


def test_recap_round_row_on_phones():
    html = read("recap.html")
    assert re.search(r'class="[^"]*\bscroll-x\b[^"]*"\s+id="round-jump"|id="round-jump"[^>]*class="[^"]*\bscroll-x\b', html)
    m = re.search(r"@media \(max-width: 640px\)\s*\{(.*?)\n\s*\}\s*\n", html, re.S)
    assert m
    body = m.group(1)
    assert "position: relative" in _rule_body(html, ".round-jump")
    assert "flex-wrap: nowrap" in body and "justify-content: flex-start" in body
    assert "scrollIntoView" not in read("recap.js")
