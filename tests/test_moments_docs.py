import re
from pathlib import Path

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _read(p):
    return p.read_text(encoding="utf-8")


def test_careers_page_has_hidden_moments_link():
    js = _read(DOCS / "player.js")
    html = _read(DOCS / "player.html")
    # The hero is rendered by player.js, so the anchor lives in its template.
    assert re.search(r'<a class="hero-moments" id="hero-moments" hidden>', js)
    assert ".hero-moments[hidden]" in html
    assert "data/moments/players.json" in js
    assert "moments.html?tab=shots&season=" in js
    assert html.index('src="moments-core.js"') < html.index('src="player.js"')


def test_about_has_big_moments_section():
    html = _read(DOCS / "about.html")
    assert 'id="big-moments"' in html
    assert 'href="#big-moments"' in html
    sec = html[html.index('id="big-moments"'):]
    sec = sec[:sec.index('about-back')]
    assert "Scoring WPA" in sec
    assert "last 5 minutes" in sec
    assert "totals are not wins" in sec
    assert "same win-probability model" in sec


def test_claude_md_documents_big_moments():
    md = project_docs.read_all()
    assert "moments.html" in md
    assert "build_big_moments.py" in md
    assert "docs/data/moments/" in md
