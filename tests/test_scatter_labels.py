import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_pages_load_helper():
    for page, script in (("game-control.html", "game-control.js"), ("index.html", "season.js")):
        html = read(page)
        tag = '<script src="chart-labels.js"></script>'
        assert tag in html, page
        assert html.index(tag) < html.index(f'<script src="{script}"></script>'), page


def test_charts_use_helper():
    assert "ChartLabels.apply(" in read("game-control.js")
    assert "ChartLabels.apply(" in read("season.js")


def test_no_all_or_nothing_toggle():
    for name in ("index.html", "season.js"):
        text = read(name)
        assert "scatter-label-btn" not in text, name
        assert "toggleScatterLabels" not in text, name


def test_no_trace_text_labels():
    assert "markers+text" not in read("game-control.js")
    season = read("season.js")
    m = re.search(r"function renderPowerScatter.*?\n}\n", season, re.S)
    assert m and "markers+text" not in m.group(0)
