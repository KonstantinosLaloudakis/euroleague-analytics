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
    said = re.search(r'checked (\d+) randomly picked moves.*?: (\d+) named the right club, (\d+) did not', about, re.S)
    assert said, 'About does not state the check'
    assert [int(x) for x in said.groups()] == [60, count['right'], count['wrong']]
    unfound = re.search(r'(\d+) without a report', about[said.start():about.index('</li>', said.start())])
    assert (int(unfound.group(1)) if unfound else 0) == count['no report']


def test_every_correction_has_a_source_and_is_on_the_pages():
    for (season, player, field), (text, url) in tr.FIXES.items():
        assert url.startswith('https://')
        data = json.loads((ROOT / f'docs/data/transfers/{season}.json').read_text(encoding='utf-8'))
        for side in {'from': ['in'], 'to': ['out'], 'via': ['in', 'out']}[field]:
            found = [r for club in data['clubs'] + data['left'] for r in club.get(side, []) + (
                club.get('there', []) if side == 'in' else []) if r['c'] == player]
            assert found, (season, player, field, side)
            if text == 'retired':
                assert [r['k'] for r in found] == ['retired'], (season, player)
                continue
            name = tc.club(text, season)[1]
            if field == 'via':
                shown = [(r['via'] or [None, None])[1] for r in found]
            else:
                shown = [r['fn' if side == 'in' else 'tn'] for r in found]
            assert name in shown, (season, player, field, side, name, shown)
