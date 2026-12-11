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
        assert "ChipRow.centreChipOnPhone(" in src, js
        assert '<script src="chip-row.js">' in _read(js.replace(".js", ".html")), js
    assert "matchMedia('(max-width: 640px)')" in _read("chip-row.js")


def test_mvp_timeline_top5_toggle():
    js = _read("mvp.js")
    assert "max-width: 640px" in js and "matchMedia" in js
    assert "Show all" in js and "Show top 5" in js


def test_finder_collapses_after_search():
    js = _read("finder.js")
    assert "matchMedia('(max-width: 640px)')" in js
    assert "summarizeSearch(" in js
    assert "'collapsed'" in js
    assert 'id="f-edit"' in _read("finder.html")
    assert "f-edit" in js


def test_finder_tap_targets():
    html = _read("finder.html")
    m = re.search(r"@media \(max-width: 640px\)\s*\{(.*?)\n    \}", html, re.S)
    assert m
    block = m.group(1)
    for sel in (".finder-form select", ".ff-checks label", ".link-btn", ".example-chip", ".btn-edit", ".c-del"):
        assert sel in block, sel
    assert block.count("min-height: 44px") >= 5


def _phone_block(src):
    return "".join(re.findall(r"@media \(max-width: 640px\)\s*\{(.*?)\n\s*\}\s*(?=\n|$)", src, re.S)) or src


def test_phone_tap_targets():
    expect = {
        "records.html": (".cat-tab", ".filter-row select"),
        "recap.html": (".round-pill",),
        "gci-history.html": (".team-pill",),
        "lineups.html": (".lineups-tabs .tab-btn",),
        "pace.html": (".pace-toggle button",),
        "index.html": (".hub-section-head a",),
        "style.css": (".chart-mode-toggle button", ".player-link--cta", ".series-hub-link::after"),
    }
    for page, sels in expect.items():
        src = _read(page)
        blocks = re.findall(r"@media \(max-width: 640px\)\s*\{(.*)", src, re.S)
        assert blocks, page
        for sel in sels:
            assert any(sel in b for b in blocks), (page, sel)
        if page != "style.css":
            assert "min-height: 44px" in src.replace("min-height:44px", "min-height: 44px"), page
