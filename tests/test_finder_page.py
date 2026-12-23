import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_finder_page_loads_shared_helpers_in_order():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    order = ['constants.js', 'names.js', 'player-links.js', 'team-logos.js', 'club-links.js', 'finder-core.js',
             'finder-streaks.js', 'finder-tables.js', 'finder.js']
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_finder_in_history_nav_after_records():
    js = (DOCS / 'nav.js').read_text(encoding='utf-8')
    assert js.index("'records.html'") < js.index("'finder.html'") < js.index("'gci-history.html'")


def test_finder_switches_are_pressed_buttons_before_the_form():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    before_form = html[:html.index('<form ')]
    for attr in ('data-who="player"', 'data-who="team"', 'data-mode="games"', 'data-mode="streaks"'):
        assert re.search(r'<button type="button" [^>]*' + attr + r'[^>]*aria-pressed="(true|false)"', before_form), attr


def test_finder_js_has_no_literal_season_years():
    for path in DOCS.glob('finder*.js'):
        js = path.read_text(encoding='utf-8')
        js = re.sub(r'const EXAMPLES_FROM = \d{4};', '', js)
        assert not re.findall(r'\b20[0-2]\d\b', js), path.name


def test_finder_pressed_switch_has_a_white_focus_ring():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    assert re.search(r'\.finder-switches button\[aria-pressed="true"\]:focus-visible \{[^}]*outline-color: #fff', html)


def test_finder_results_can_take_focus_after_retry():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    assert re.search(r'<section id="results"[^>]*tabindex="-1"', html)
