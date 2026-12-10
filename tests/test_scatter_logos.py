from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_pages_load_logos_helper():
    for page, script in (("game-control.html", "game-control.js"), ("index.html", "season.js")):
        html = read(page)
        tag = '<script src="chart-logos.js"></script>'
        assert tag in html, page
        assert html.index(tag) < html.index(f'<script src="{script}"></script>'), page
        assert "chart-labels.js" not in html, page


def test_old_helper_removed():
    assert not (DOCS / "chart-labels.js").exists()


def test_charts_use_logos():
    assert "ChartLogos.apply(" in read("season.js")
    assert "ChartLogos.apply(" in read("game-control.js")


def test_hub_captions():
    s = read("season.js")
    for w in ("Defense-first", "Offense-first", "Struggling", "Elite"):
        assert w in s
    assert "'Offensive'" not in s and "'Defensive'" not in s


def test_game_control_captions():
    assert "High control · High drama" in read("game-control.js")


def test_no_text_labels():
    for name in ("season.js", "game-control.js"):
        assert "markers+text" not in read(name), name
    assert "scatter-label-btn" not in read("index.html")


def test_scatter_axes_are_fixed():
    # Logos are sized in data units, so zooming would blow them up.
    assert read("season.js").count("fixedrange: true") >= 2
    assert read("game-control.js").count("fixedrange: true") >= 2
