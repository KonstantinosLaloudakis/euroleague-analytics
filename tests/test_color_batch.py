"""Source checks for the color batch."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_text_muted_is_readable():
    assert "--text-muted: #8b93a1" in read("style.css")


def test_heat_shade_loads_before_season():
    html = read("index.html")
    assert "heat-shade.js" in html
    assert html.index("heat-shade.js") < html.index('season.js"')


def test_odds_use_shared_shade():
    js = read("season.js")
    m = re.search(r"colorMap\s*=\s*\{[^}]*\}", js)
    assert m is None or ("#22c55e" not in m.group(0) and "#3b82f6" not in m.group(0))
    body = js[js.index("function pctCell"):]
    body = body[:body.index("function getSorted")]
    assert "HeatShade" in body
    assert "cutoff-top6': '#22c55e'" not in js
    assert not re.search(r"pctCell\([^)]*'#", js)


def test_team_pill_has_text_color():
    m = re.search(r"\.team-pill\s*\{([^}]*)\}", read("gci-history.html"))
    assert m
    assert re.search(r"color\s*:\s*var\(--text-secondary\)", m.group(1))


def test_no_muted_grey_text_in_js():
    for p in DOCS.glob("*.js"):
        src = p.read_text(encoding="utf-8")
        assert not re.search(r"color:\s*'#6b7280'\s*,\s*size", src), p.name
        assert not re.search(r"(tickfont|font)\s*:\s*\{[^}]*color:\s*'#6b7280'", src), p.name
        assert 'color:#6b7280"' not in src, p.name
        assert 'fill="#6b7280"' not in src, p.name


def test_fgp_cell_uses_heat_shade():
    js = read("shots.js")
    body = js[js.index("function fgpCell"):]
    body = body[:body.index("function renderPaintPlayers")]
    assert "HeatShade" in body
    for c in ("#22c55e", "#a3e635", "#fbbf24", "#f87171"):
        assert c not in body


def test_shots_loads_heat_shade_first():
    html = read("shots.html")
    assert html.index("heat-shade.js") < html.index('shots.js"')


def test_accuracy_dots_single_color():
    assert "accByRound.map(" not in read("season.js")


def test_mvp_lines_straight():
    js = read("mvp.js")
    assert "'spline'" not in js
    assert "shape: 'linear'" in js


def _between(js, start, end):
    i = js.index(start)
    return js[i:js.index(end, i)]


def test_paint_court_one_hue():
    body = _between(read("shots.js"), "function buildPaintCourt", "\n}\n")
    assert "HeatShade" in body and "fgColor" not in body
    for c in ("#22c55e", "#86efac", "#fbbf24", "#fb923c", "#ef4444"):
        assert c not in body


def test_team_playoff_odds_one_hue():
    body = _between(read("team.js"), "function renderPlayoffOdds", "// Projected wins")
    for c in ("accent-green", "accent-gold", "accent-red"):
        assert c not in body


def test_seed_prob_text_neutral():
    js = read("playoffs.js")
    assert "probColor" not in js


def test_pir_single_emphasis():
    line = [l for l in read("recap.js").splitlines() if "const pirColor" in l][0]
    assert "accent-green" not in line and "accent-blue" not in line


def test_eliminated_rows_dimmed():
    m = re.search(r"tr\.eliminated td\s*\{([^}]*)\}", read("title-race.html"))
    assert m and "opacity" in m.group(1)
