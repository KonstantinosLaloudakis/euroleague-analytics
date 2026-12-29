"""Every page shows the shared error box instead of raw errors or pipeline wording."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / 'docs'


def test_no_error_object_in_page_html():
    # `${err...}` may only appear on console.* lines
    for p in DOCS.glob('*.js'):
        for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
            if re.search(r'\$\{\s*err', line) and 'console.' not in line:
                raise AssertionError(f'{p.name}:{i}: {line.strip()}')


def test_pages_using_error_state_load_it_first():
    for html in DOCS.glob('*.html'):
        src = html.read_text(encoding='utf-8')
        own = [s for s in re.findall(r'<script src="([a-z0-9-]+\.js)"', src)
               if s != 'error-state.js'
               and 'ErrorState' in (DOCS / s).read_text(encoding='utf-8')]
        for s in own:
            assert 'src="error-state.js"' in src, (html.name, s)
            assert src.index('src="error-state.js"') < src.index(f'src="{s}"'), (html.name, s)


def test_no_bare_pipeline_wording():
    for p in DOCS.glob('*.js'):
        assert 'Run the data pipeline first' not in p.read_text(encoding='utf-8'), p.name


def test_failure_paths_use_error_state():
    pages = ['player', 'series', 'compare', 'game-control', 'gci-history', 'h2h', 'lineups',
             'mvp', 'network', 'pace', 'players', 'playoffs', 'recap', 'records', 'season',
             'shots', 'team', 'title-race', 'finder']
    for name in pages:
        assert 'ErrorState.' in (DOCS / f'{name}.js').read_text(encoding='utf-8'), name


def test_no_old_error_wording_in_html():
    # Old wording may only be logged. finder.js "<season> could not be loaded" is a
    # partial-failure note under the results (one season failed), not a page failure; so is Shot Quality's
    # "sq-zone-fail" line (one zone list failed, the rest of the page works).
    pat = re.compile(r'Failed to load|Could not load|could not be loaded|class="error-msg"')
    for p in DOCS.glob('*.js'):
        for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
            if pat.search(line) and 'console.' not in line and 'result-fails' not in line and 'sq-zone-fail' not in line:
                raise AssertionError(f'{p.name}:{i}: {line.strip()}')


def test_player_js_has_no_silent_catch_return():
    # The welcome page's career-data load must report failures (game cards below are optional)
    src = (DOCS / 'player.js').read_text(encoding='utf-8')
    src = src[src.index('async function showWelcome'):src.index('async function addTopPerformers')]
    assert not re.search(r'catch\s*(\(\w*\))?\s*\{\s*return;?\s*\}', src)


def test_no_pipeline_instructions_in_static_load_error_blocks():
    for html in DOCS.glob('*.html'):
        m = re.search(r'<div id="load-error".*?</div>', html.read_text(encoding='utf-8'), re.S)
        if m:
            assert 'export_dashboard_data' not in m.group(0), html.name


def test_series_error_has_no_developer_wording():
    src = (DOCS / 'series.js').read_text(encoding='utf-8')
    assert 'Invalid series id' not in src and 'Valid ids' not in src


def test_replay_message_overlays_chart_area():
    css = (DOCS / 'style.css').read_text(encoding='utf-8')
    assert re.search(r'#replay-message:not\(:empty\)\s*\{[^}]*position:\s*absolute', css)
