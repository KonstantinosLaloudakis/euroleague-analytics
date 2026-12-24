"""The hand check of the Transfers page: About's numbers are the report's table, and every correction is on the pages."""
import json
import re
from pathlib import Path

import transfer_clubs as tc
import transfers as tr

ROOT = Path(__file__).resolve().parent.parent


def _sample():
    """The verdicts of the report's table of 60."""
    text = (ROOT / 'superpowers/reports/2026-12-24-transfers-check.md').read_text(encoding='utf-8')
    table = text[text.index('## The 60'):text.index('## Disagreements')]
    return re.findall(r'^\| \d+ \| (in|out) \|.*\| (right|wrong|no report) \|$', table, re.M)


def test_about_states_the_reports_numbers():
    rows = _sample()
    assert [side for side, _ in rows].count('in') == 30 and len(rows) == 60
    count = {v: sum(x == v for _, x in rows) for v in ('right', 'wrong', 'no report')}
    about = (ROOT / 'docs/about.html').read_text(encoding='utf-8')
    said = re.search(r'checked (\d+) moves picked at random.*?: (\d+) were right, (\d+) wrong and (\d+) without a report',
                     about, re.S)
    assert said, 'About does not state the check'
    assert [int(x) for x in said.groups()] == [60, count['right'], count['wrong'], count['no report']]


def test_every_correction_has_a_source_and_is_on_the_pages():
    for (season, player, field), (text, url) in tr.FIXES.items():
        assert url.startswith('https://')
        data = json.loads((ROOT / f'docs/data/transfers/{season}.json').read_text(encoding='utf-8'))
        side = 'out' if field == 'to' else 'in'
        found = [r for club in data['clubs'] for r in club[side] if r['c'] == player]
        assert found, (season, player, field)
        if text == 'retired':
            assert found[0]['k'] == 'retired'
            continue
        name = tc.club(text, season)[1]
        shown = {'from': lambda r: r['fn'], 'to': lambda r: r['tn'], 'via': lambda r: (r['via'] or [None, None])[1]}
        assert name in [shown[field](r) for r in found], (season, player, field, name)
