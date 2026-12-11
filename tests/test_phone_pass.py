"""Static checks for the phone-usability pass."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_team_pickers_scroll_row_on_phones():
    for page in ("team.html", "network.html", "game-control.html"):
        m = re.search(r"@media \(max-width: 640px\)\s*\{\s*\.team-selector-grid\s*\{([^}]*)\}", _read(page))
        assert m, page
        assert "overflow-x: auto" in m.group(1), page
        assert "grid-auto-flow: column" in m.group(1), page


def test_selected_chip_scrolls_into_view():
    for js in ("team.js", "network.js", "game-control.js"):
        src = _read(js)
        assert "scrollIntoView(" in src, js
        assert "matchMedia('(max-width: 640px)')" in src, js


def test_mvp_timeline_top5_toggle():
    js = _read("mvp.js")
    assert "max-width: 640px" in js and "matchMedia" in js
    assert "Show all" in js and "Show top 5" in js
