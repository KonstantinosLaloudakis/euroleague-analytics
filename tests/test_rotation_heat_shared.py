"""The rotation heatmap card is shared by pages: one script, one set of styles."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_team_page_loads_the_shared_card():
    html = _read("team.html")
    order = [html.index(f'<script src="{s}">') for s in
             ("constants.js", "player-links.js", "rotation-heat-core.js", "rotation-heat.js", "team.js")]
    assert order == sorted(order)
    root = re.search(r'<div[^>]*id="rotation-heat-card"[^>]*>(.*?)</div>', html, re.S)
    assert 'class="stat-card"' in root.group(0) and "hidden" in root.group(0)
    assert not root.group(1).strip()
    js = _read("team.js")
    assert "RotationHeatCard.mount(" in js
    assert "rh-grid" not in js and "data/rotations/" not in js


def test_card_styles_live_in_the_shared_stylesheet():
    css = _read("style.css")
    for sel in (".rh-head", ".rh-row", ".rh-stats", ".rh-toggle", "select.rh-season", ".rh-readout"):
        assert sel in css, sel
    assert ".rh-" not in _read("team.html") and "#rh-" not in _read("team.html") + css


def test_card_script_uses_no_element_ids():
    js = _read("rotation-heat.js")
    assert ' id="' not in js and "getElementById" not in js
    assert "window.RotationHeatCard" in js
