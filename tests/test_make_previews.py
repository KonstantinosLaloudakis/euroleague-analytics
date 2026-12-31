"""The preview pictures of the story pages and of the site show what their data say."""
import copy
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import make_previews as mp  # noqa: E402

DOCS = ROOT / 'docs'
NAMES = ['how-the-game-changed', 'how-players-age', 'home-court', 'the-bonus', 'fouls-drawn']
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


def write_data(docs, name, data):
    target = docs / 'data' / mp.STORIES[name][0]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data), encoding='utf-8')


@pytest.fixture
def site_copy(tmp_path):
    """A docs folder with made-up JSON for which all five findings hold, whatever today's data say."""
    for name, data in zip(NAMES, (changed(), aged(), home(), bonus(), drawn())):
        write_data(tmp_path, name, data)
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


SURNAMES = ['SCHORTSANITIS', 'DE COLO', 'MCCALEBB', 'REYES', 'MOTLEY']


def drawn(values=(10.16, 8.39, 8.2, 8.14, 7.59), surnames=SURNAMES, avg=4.16):
    players = [{'c': f'P{i}', 'n': f'{s}, AL', 'v': v} for i, (s, v) in enumerate(zip(surnames, values))]
    return {'span': {'from': 2000, 'to': 2001}, 'most': {'min': 2000, 'avg': avg, 'players': players}}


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
    for fn, data, key in ((mp.game_changed, changed(), 'sh3'), (mp.home_court, home(), 'v')):
        other = copy.deepcopy(data)
        row = next(r for r in other['rows'] if r['s'] == other['current'])
        row[key] = 77.0
        assert fn(other) == fn(data) is not None
        # before a season starts there is no current one (current is null): every row is a finished one
        other['current'] = None
        assert fn(other)['values'] == fn(data)['values'] + [77.0]


def test_the_figure_and_line_of_each_page():
    said = {(s['page'], s['big'], s['line']) for s in (mp.game_changed(changed()), mp.players_age(aged()),
                                                       mp.home_court(home()), mp.the_bonus(bonus()))}
    assert said == {
        ('How the Game Changed', '30% → 41%', 'Threes as a share of all shots, 2000-01 to 2001-02'),
        ('How Players Age', '24 to 29', 'Roughly a player’s best years. Line: how minutes change with age'),
        ('Home Court', '+4 points', 'What playing at home is worth a game, since 2000-01'),
        ('The Bonus', '25% → 86%', 'Team fouls that bring two free throws: 4th of the quarter, then 5th')}
    assert mp.home_court(home(v=1.2))['big'] == '+1 point'
    assert mp.home_court(home(v=2.5))['big'] == '+3 points'      # halves go up, as on the page


def test_the_charts_of_each_page():
    assert mp.game_changed(changed())['values'] == [30.05, 41.2]
    court = mp.home_court(home())
    assert court['values'] == [4.0, 3.0]      # a bar a season, not the current one
    assert court['labels'] == ['2000-01', '2001-02']
    fouls = mp.the_bonus(bonus())
    assert fouls['labels'] == ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th+']
    assert fouls['hot'] == [False] * 4 + [True] * 3
    sources = [s['source'] for s in (mp.game_changed(changed()), mp.players_age(aged()), court, fouls)]
    assert sources == ['Data: euroleague.net', 'Data: euroleague.net and FIBA', 'Data: euroleague.net',
                       'Data: euroleague.net']


def test_the_second_competition_of_a_season_is_not_on_the_picture():
    # the average and the page's own chart leave the SuproLeague out
    without = home()
    without['rows'] = [r for r in without['rows'] if 'comp' not in r]
    assert len(without['rows']) < len(home()['rows'])
    assert mp.home_court(without) == mp.home_court(home())


def test_the_line_of_each_page_fits_on_one_line():
    canvas = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    for spec in (mp.game_changed(changed()), mp.players_age(aged()), mp.home_court(home()), mp.the_bonus(bonus()),
                 mp.fouls_drawn(drawn())):
        font, lines = mp._fit_lines(canvas, spec['line'], 1080)
        assert lines == [spec['line']] and font.size == 36 * mp.SCALE, spec['page']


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


def damaged(data, *path, value):
    """A copy of `data` with `value` at `path`."""
    data = copy.deepcopy(data)
    at = data
    for key in path[:-1]:
        at = at[key]
    at[path[-1]] = value
    return data


@pytest.mark.parametrize('best', [[None, None], [18, 29], [24, 40], [29, 24], [24, 24], [24], [24, 27, 29]])
def test_no_picture_for_best_years_that_are_not_two_of_the_ages(best):
    assert mp.players_age(damaged(aged(), 'best', value=best)) is None


def test_no_picture_from_damaged_values():
    """What would break the drawing, or put a wrong season on it, gives no description."""
    one_age = {'best': [24, 29], 'ages': [24], 'curves': {'min': {'v': [0]}}}
    assert mp.players_age(one_age) is None
    assert mp.players_age(damaged(aged(), 'ages', 3, value=None)) is None
    assert mp.players_age(damaged(aged(), 'curves', 'min', 'v', 3, value=1e308)) is None
    assert mp.game_changed(damaged(changed(), 'rows', value=changed()['rows'][::2])) is None      # one finished row
    assert mp.game_changed(damaged(changed(), 'rows', 0, 's', value=None)) is None
    assert mp.game_changed(damaged(changed(), 'rows', 1, 'sh3', value=1e300)) is None
    assert mp.home_court(damaged(home(), 'spans', 'new', 'v', value=1e300)) is None
    assert mp.the_bonus({'fts': bonus()['fts'][:3]}) is None
    assert mp.the_bonus({'fts': [f for f in bonus()['fts'] if f['k'] != 4]}) is None
    assert mp.the_bonus(damaged(bonus(), 'fts', 4, 'k', value=None)) is None
    for path, value in ((('spans', 'new', 'from'), None), (('rows', 1, 's'), None)):
        with pytest.raises(TypeError):      # main answers with the warning
            mp.home_court(damaged(home(), *path, value=value))


@pytest.mark.parametrize('name, data', [
    ('how-players-age', damaged(aged(), 'best', value=[18, 29])),
    ('how-players-age', damaged(aged(), 'best', value=[None, None])),
    ('home-court', damaged(home(), 'spans', 'new', 'from', value=None)),
    ('the-bonus', {'fts': bonus()['fts'][:3]}),
], ids=['best outside', 'best null', 'from null', 'no fifth foul'])
def test_damaged_values_warn_and_the_other_pictures_are_drawn(site_copy, capsys, name, data):
    write_data(site_copy, name, data)
    assert mp.main(docs=site_copy) == 0
    assert [p.exists() for p in pictures(site_copy)] == [p.stem != name for p in pictures(site_copy)]
    assert f'WARNING {name}' in capsys.readouterr().out


def test_a_failed_save_leaves_no_temporary_file(tmp_path, monkeypatch):
    def fail(self, path, *args, **kwargs):
        Path(path).write_bytes(b'half a picture')
        raise OSError('disk full')

    old = tmp_path / 'old.png'
    old.write_bytes(b'the old picture')
    monkeypatch.setattr(Image.Image, 'save', fail)
    with pytest.raises(OSError, match='disk full'):
        mp.save(mp.site(), old)
    assert list(tmp_path.iterdir()) == [old] and old.read_bytes() == b'the old picture'


def test_a_second_run_writes_nothing(site_copy):
    assert mp.main(docs=site_copy) == 0
    before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in pictures(site_copy)]
    assert mp.main(docs=site_copy) == 0
    assert [(p.read_bytes(), p.stat().st_mtime_ns) for p in pictures(site_copy)] == before


@pytest.mark.parametrize('damage', [None, '{"rows": [', '[]', '{}', 'null'],
                         ids=['missing', 'cut off', 'list', 'empty', 'null'])
@pytest.mark.parametrize('name', ['how-the-game-changed', 'fouls-drawn'])
def test_a_damaged_file_keeps_its_picture_and_only_its_own(site_copy, capsys, name, damage):
    data_file = site_copy / 'data' / mp.STORIES[name][0]
    (site_copy / 'previews').mkdir()
    old = site_copy / 'previews' / f'{name}.png'
    other = {'how-the-game-changed': changed(25, 41), 'fouls-drawn': drawn(avg=3.0)}[name]
    mp.save(mp.STORIES[name][1](other), old)      # a picture that differs from what the data say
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


@pytest.mark.parametrize('best', [[20, 21], [35, 36], [27, 28], [21, 28], [24, 29]])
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


def test_the_picture_of_fouls_drawn():
    assert mp.fouls_drawn(drawn()) == {
        'style': mp.STYLE, 'kind': 'bars', 'page': 'Fouls Drawn', 'big': '10.2 fouls',
        'line': 'Drawn per 40 minutes by Schortsanitis, the most in any career',
        'source': 'Careers of 2,000+ minutes, 2000-01 to 2001-02. Data: euroleague.net',
        'values': [10.16, 8.39, 8.2, 8.14, 7.59, 4.16],
        'labels': ['Schortsanitis', 'De Colo', 'McCalebb', 'Reyes', 'Motley', 'Average'],
        'hot': [True] * 5 + [False]}
    assert mp.STORIES['fouls-drawn'] == ('fouls_drawn/index.json', mp.fouls_drawn)


@pytest.mark.parametrize('raw, said', [('DE COLO, NANDO', 'De Colo'), ('MCCALEBB, BO', 'McCalebb'),
                                       ("O'BRYANT, JOHNNY", "O'Bryant"), ('WEBB III, JAMES', 'Webb III'),
                                       ('BOSTON JR, BRANDON', 'Boston Jr.')])
def test_surnames_read_as_on_the_site(raw, said):
    data = drawn()
    data['most']['players'][0]['n'] = raw
    spec = mp.fouls_drawn(data)
    assert spec['labels'][0] == said and f' by {said}, ' in spec['line']


@pytest.mark.parametrize('data', [
    drawn(values=(8.44, 8.36, 8.2, 8.14, 7.59)),        # both say 8.4
    drawn(values=(10.16, 8.39, 8.2, 8.14)),
    drawn(values=(10.16, 8.39, 8.2, 8.14, 7.59, 7.0), surnames=SURNAMES + ['SIXTH']),
    drawn(values=(10.16, 8.39, None, 8.14, 7.59)),
    drawn(values=(10.16, 8.39, 8.2, 8.14, float('nan'))),
    drawn(avg=None),
    drawn(avg=10.16),
    drawn(surnames=['', 'DE COLO', 'MCCALEBB', 'REYES', 'MOTLEY']),
    damaged(drawn(), 'most', value=None),
    damaged(drawn(), 'span', value=None),
], ids=['tie as shown', 'four', 'six', 'null value', 'nan', 'null average', 'not above average', 'no surname',
        'no most', 'no span'])
def test_no_picture_of_fouls_drawn_without_its_finding(data):
    assert mp.fouls_drawn(data) is None


@pytest.mark.parametrize('most', ['absent', 'null'])
def test_an_index_without_most_keeps_the_old_picture(site_copy, capsys, most):
    assert mp.main(docs=site_copy) == 0
    old = site_copy / 'previews' / 'fouls-drawn.png'
    before = old.read_bytes()
    data = drawn()
    if most == 'absent':
        del data['most']
    else:
        data['most'], data['span'] = None, None
    write_data(site_copy, 'fouls-drawn', data)
    capsys.readouterr()
    assert mp.main(docs=site_copy) == 0
    assert old.read_bytes() == before
    assert 'WARNING fouls-drawn' in capsys.readouterr().out


def boxes_and_labels(spec):
    boxes, _ = mp.bar_boxes(spec['values'], 60, 400, 1080, 100)
    font, labels = mp.bar_labels(spec['labels'], boxes)
    canvas = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    spans = []
    for text, x, anchor in labels:
        width = canvas.textlength(text, font=font) / mp.SCALE
        left = x - width * {'ls': 0, 'ms': 0.5, 'rs': 1}[anchor]
        spans.append((left, left + width))
    return boxes, font, spans


def test_long_surnames_stay_in_their_own_columns():
    spec = mp.fouls_drawn(drawn(surnames=['PAPADOPOULOS-SCHORTSANITIS', 'GONZALEZ DE LAS CUEVAS', 'LOPEZ DE VINUESA',
                                          'VAN DEN SPIEGEL', 'DE SOUSA MOREIRA FILHO']))
    boxes, font, spans = boxes_and_labels(spec)
    assert len(spans) == 6 and font.size < 22 * mp.SCALE
    for (left, right), box in zip(spans, boxes):
        assert box[0] - 0.01 <= left and right <= box[2] + 0.01
    assert margins_are_empty(mp.draw(spec))


def test_labels_that_fit_keep_their_size():
    for spec in (mp.fouls_drawn(drawn()), mp.the_bonus(bonus()), mp.home_court(home())):
        assert boxes_and_labels(spec)[1].size == 22 * mp.SCALE, spec['page']
    # where only the end bars are labelled, a label may be wider than its bar and lines up with the outer edge
    boxes, font, spans = boxes_and_labels({'values': [1] * 26, 'labels': ['2000-01'] + [''] * 24 + ['2025-26']})
    assert font.size == 22 * mp.SCALE and len(spans) == 2
    assert spans[0][0] == boxes[0][0] and spans[1][1] == pytest.approx(boxes[-1][2])
