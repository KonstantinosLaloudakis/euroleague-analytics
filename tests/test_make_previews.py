"""The preview pictures of the story pages and of the site show what their data say."""
import copy
import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import make_previews as mp  # noqa: E402

DOCS = ROOT / 'docs'
NAMES = ['how-the-game-changed', 'how-players-age', 'home-court', 'the-bonus']
BACKGROUND = (15, 17, 23)


def load(name):
    with open(DOCS / 'data' / mp.STORIES[name][0], encoding='utf-8') as f:
        return json.load(f)


def real_specs():
    """{picture path under docs: its description from the current data}, without the findings that do not hold."""
    specs = {f'previews/{name}.png': fn(load(name)) for name, (_, fn) in mp.STORIES.items()}
    specs['og-image.png'] = mp.site()
    return {path: spec for path, spec in specs.items() if spec is not None}


def pictures(docs):
    return [docs / 'previews' / f'{n}.png' for n in NAMES] + [docs / 'og-image.png']


@pytest.fixture
def site_copy(tmp_path):
    """A docs folder with the stories' JSON only."""
    for name, (file, _) in mp.STORIES.items():
        target = tmp_path / 'data' / file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(DOCS / 'data' / file, target)
    return tmp_path


def changed(first=30.05, last=41.2):
    return {'current': 2002, 'rows': [{'s': 2000, 'sh3': first}, {'s': 2001, 'sh3': last}, {'s': 2002, 'sh3': 99}]}


def aged(best=(24, 29)):
    return {'best': list(best) if best else best, 'ages': list(range(20, 37)),
            'curves': {'min': {'v': [-abs(a - 27) for a in range(20, 37)]}}}


def home(v=3.918, e=0.342, season_v=4.0):
    return {'current': 2002, 'spans': {'new': {'from': 2000, 'v': v, 'e': e}},
            'rows': [{'s': 1999, 'v': 5.0}, {'s': 2000, 'v': season_v}, {'s': 2000, 'v': 2.0, 'comp': 'S'},
                     {'s': 2001, 'v': 3.0}, {'s': 2002, 'v': 50.0}]}


def bonus(fourth=24.6, fifth=86.1):
    shares = [23.4, 24.1, 24.5, fourth, fifth, 88.4, 89.2]
    return {'fts': [{'k': k, 'share': s} for k, s in enumerate(shares, 1)]}


def test_each_picture_shows_what_its_page_says():
    specs = real_specs()
    assert specs
    for path, spec in specs.items():
        assert mp.drawn_from(DOCS / path) == spec, path


def test_pictures_have_the_size_that_sites_ask_for():
    for path in pictures(DOCS):
        with Image.open(path) as im:
            assert im.size == (1200, 630), path
        assert os.path.getsize(path) < 300_000, path


def test_figures_come_from_finished_seasons():
    for name, key in (('how-the-game-changed', 'sh3'), ('home-court', 'v')):
        data, fn = load(name), mp.STORIES[name][1]
        other = copy.deepcopy(data)
        rows = [r for r in other['rows'] if r['s'] == other['current']]
        assert rows
        for r in rows:
            r[key] = 99.0
        assert fn(other) == fn(data) is not None, name


def test_the_figure_and_line_of_each_page():
    said = {(s['page'], s['big'], s['line']) for s in (mp.game_changed(changed()), mp.players_age(aged()),
                                                       mp.home_court(home()), mp.the_bonus(bonus()))}
    assert said == {
        ('How the Game Changed', '30% → 41%', 'Threes as a share of all shots, 2000-01 to 2001-02'),
        ('How Players Age', '24 to 29', 'Roughly a player’s best years. Line: minutes a game by age'),
        ('Home Court', '+4 points', 'What playing at home is worth a game, since 2000-01'),
        ('The Bonus', '25% → 86%', 'Fouls that bring two free throws: 4th of the quarter, then 5th')}
    assert mp.home_court(home(v=1.2))['big'] == '+1 point'
    assert mp.home_court(home(v=2.5))['big'] == '+3 points'      # halves go up, as on the page


def test_the_charts_of_each_page():
    assert mp.game_changed(changed())['values'] == [30.05, 41.2]
    court = mp.home_court(home())
    assert court['values'] == [4.0, 2.0, 3.0]      # both rows of the first season, not the current one
    assert court['labels'] == ['2000-01', '', '2001-02']
    fouls = mp.the_bonus(bonus())
    assert fouls['labels'] == ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th+']
    assert fouls['hot'] == [False] * 4 + [True] * 3
    sources = [s['source'] for s in (mp.game_changed(changed()), mp.players_age(aged()), court, fouls)]
    assert sources == ['Data: euroleague.net', 'Data: euroleague.net and FIBA', 'Data: euroleague.net and FIBA',
                       'Data: euroleague.net']


def test_no_picture_without_its_finding():
    assert mp.game_changed(changed(41, 30)) is None
    assert mp.game_changed(changed(30.4, 29.6)) is None      # both say 30%
    assert mp.game_changed(changed(None, 41)) is None
    assert mp.players_age(aged(best=None)) is None
    old = aged()
    old['curves']['min']['v'][3] = None
    assert mp.players_age(old) is None
    assert mp.home_court(home(v=0.3, e=0.342)) is None
    assert mp.home_court(home(v=0.342, e=0.342)) is None
    assert mp.home_court(home(v=0.4, e=0.1)) is None      # rounds to no point
    assert mp.home_court(home(v=None)) is None
    assert mp.home_court(home(season_v=None)) is None
    assert mp.the_bonus(bonus(fifth=74)) is None
    assert mp.the_bonus(bonus(fourth=44, fifth=86)) is None
    assert mp.the_bonus(bonus(fourth=None)) is None
    gap = bonus()
    gap['fts'][0]['share'] = None
    assert mp.the_bonus(gap) is None


def test_a_second_run_writes_nothing(site_copy):
    assert mp.main(docs=site_copy) == 0
    before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in pictures(site_copy)]
    assert mp.main(docs=site_copy) == 0
    assert [(p.read_bytes(), p.stat().st_mtime_ns) for p in pictures(site_copy)] == before


@pytest.mark.parametrize('damage', [None, '{"rows": [', '[]', '{}'], ids=['missing', 'cut off', 'list', 'empty'])
def test_a_damaged_file_keeps_its_picture_and_only_its_own(site_copy, capsys, damage):
    name = 'how-the-game-changed'
    data_file = site_copy / 'data' / mp.STORIES[name][0]
    (site_copy / 'previews').mkdir()
    old = site_copy / 'previews' / f'{name}.png'
    mp.save(mp.game_changed(changed()), old)      # a picture whose figure differs from today's
    before = old.read_bytes()
    if damage is None:
        data_file.unlink()
    else:
        data_file.write_text(damage, encoding='utf-8')
    assert mp.main(docs=site_copy) == 0
    assert old.read_bytes() == before
    warnings = [line for line in capsys.readouterr().out.splitlines() if 'WARNING' in line]
    assert len(warnings) == 1 and warnings[0].startswith('WARNING') and name in warnings[0]
    assert all(p.exists() for p in pictures(site_copy))


def test_a_finding_that_no_longer_holds_keeps_the_old_picture(site_copy, capsys):
    assert mp.main(docs=site_copy) == 0
    old = site_copy / 'previews' / 'the-bonus.png'
    before = old.read_bytes()
    (site_copy / 'data' / 'team_fouls' / 'index.json').write_text(json.dumps(bonus(fifth=50)), encoding='utf-8')
    capsys.readouterr()
    assert mp.main(docs=site_copy) == 0
    assert old.read_bytes() == before
    assert 'WARNING the-bonus' in capsys.readouterr().out


def test_a_damaged_or_foreign_png_is_drawn_again(site_copy):
    assert mp.main(docs=site_copy) == 0
    text, cut, foreign = pictures(site_copy)[:3]
    good = [p.read_bytes() for p in (text, cut, foreign)]
    text.write_text('not a picture', encoding='utf-8')
    cut.write_bytes(good[1][:len(good[1]) // 2])
    Image.new('RGB', (1200, 630)).save(foreign)
    assert [mp.drawn_from(p) for p in (text, cut, foreign)] == [None] * 3
    assert mp.main(docs=site_copy) == 0
    assert [p.read_bytes() for p in (text, cut, foreign)] == good
    assert not list(site_copy.rglob('*.tmp'))


def margins_are_empty(im):
    """Only the background left of x = 40 and right of x = 1160, below the top bar."""
    return all(im.crop(box).getcolors() == [(40 * 616, BACKGROUND)] for box in ((0, 14, 40, 630), (1160, 14, 1200, 630)))


def test_long_texts_stay_inside():
    long = dict(mp.game_changed(changed()), big='100% → 100%', line=('Threes and more threes ' * 5)[:90])
    assert len(long['line']) == 90
    assert margins_are_empty(mp.draw(long))
    assert margins_are_empty(mp.draw(dict(long, line='x' * 90)))
    for path, spec in real_specs().items():
        assert margins_are_empty(mp.draw(spec)), path


@pytest.mark.parametrize('best', [[20, 21], [35, 36], [27, 28], [21, 28], [24, 29], [27, 27]])
def test_labels_never_repeat_or_overlap(best):
    spec = mp.players_age(aged(best))
    mp.draw(spec)
    labels = mp.age_labels(spec['ages'], spec['best'], 60, 1080)
    texts = [t for t, _, _ in labels]
    assert len(set(texts)) == len(texts)
    spans = sorted((left, right) for _, left, right in labels)
    assert all(a[1] < b[0] for a, b in zip(spans, spans[1:]))
    assert spans[0][0] >= 60 and spans[-1][1] <= 1140
    assert {str(b) for b in best} <= set(texts)


def test_the_labels_of_todays_ages():
    assert [t for t, _, _ in mp.age_labels(list(range(20, 37)), [24, 29], 60, 1080)] == ['age 20', '24', '29', '36']


def test_a_negative_season_goes_down_from_zero():
    boxes, zero = mp.bar_boxes([4, -2, 3], 60, 400, 1080, 100)
    (_, top1, _, low1), (_, top2, _, low2), (_, top3, _, low3) = boxes
    assert low1 == low3 == zero and top1 < top3 < zero
    assert top2 == zero and low2 > zero
    assert top1 == 400 and low2 == 500
    for values in ([3, 3, 3], [0, 0]):
        mp.draw(dict(mp.home_court(home()), values=values, labels=[''] * len(values), hot=[True] * len(values)))
    mp.draw(mp.game_changed(changed()) | {'values': [5, 5, 5]})
