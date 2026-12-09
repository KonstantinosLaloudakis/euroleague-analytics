import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_finder_page_loads_shared_helpers_in_order():
    html = (DOCS / 'finder.html').read_text(encoding='utf-8')
    order = ['constants.js', 'names.js', 'player-links.js', 'team-logos.js', 'finder-core.js', 'finder.js']
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_finder_in_history_nav_after_records():
    js = (DOCS / 'nav.js').read_text(encoding='utf-8')
    assert js.index("'records.html'") < js.index("'finder.html'") < js.index("'gci-history.html'")


def test_finder_js_has_no_literal_season_years():
    js = (DOCS / 'finder.js').read_text(encoding='utf-8')
    assert not re.findall(r'\b20[0-2]\d\b', js.replace('2015', ''))
