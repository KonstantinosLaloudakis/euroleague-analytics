"""Draw the pictures shown when a link is shared: one for each story page, from its JSON, and docs/og-image.png.

Each PNG carries the description it was drawn from, and is drawn again only when that description changes."""
import json
import os

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

from coaches import display_name
from season_config import FIRST_FIBA_SEASON, season_label

ROOT = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(ROOT, 'docs')
W, H = 1200, 630  # the size social sites ask for
STYLE = 1         # raise it when the drawing changes, so that every picture is drawn again
SCALE = 2         # drawn this much larger and scaled down, for smooth edges

TITLE = 'EuroLeague Analytics'
SUBTITLE = f'Every season since {season_label(FIRST_FIBA_SEASON)}  |  8,500+ games'
TOPICS = ['Player impact', 'Win probability', 'Shot quality', 'Title odds', 'MVP race']
LEAGUE = 'Data: euroleague.net'
BOTH = 'Data: euroleague.net and FIBA'

BG, TEXT, SOFT, MUTED = '#0f1117', '#f0f0f5', '#d1d5db', '#9ca3af'
PURPLE, BLUE, GREY, BAND = '#a855f7', '#3b82f6', '#4b4d5e', '#2a1b3d'


# ── What each picture says ──

def _whole(v):
    """Halves go up, as on the pages (the figures here are not negative)."""
    return int(v + 0.5)


def _numbers(values):
    """Whether there are values and each is a number that can be drawn: no null, NaN or absurd size."""
    return bool(values) and all(isinstance(v, (int, float)) and abs(v) <= 10_000 for v in values)


def _finished(d):
    return [r for r in d['rows'] if r['s'] != d['current']]


def _story(kind, page, big, line, source, **chart):
    return {'style': STYLE, 'kind': kind, 'page': page, 'big': big, 'line': line, 'source': source, **chart}


def game_changed(d):
    rows = _finished(d)
    values = [r['sh3'] for r in rows]
    if not _numbers(values) or not _numbers([r['s'] for r in rows]) or _whole(values[-1]) <= _whole(values[0]):
        return None
    first, last = season_label(rows[0]['s']), season_label(rows[-1]['s'])
    return _story('line', 'How the Game Changed', f'{_whole(values[0])}% → {_whole(values[-1])}%',
                  f'Threes as a share of all shots, {first} to {last}', LEAGUE, values=values, labels=[first, last])


def players_age(d):
    best, ages, values = d['best'], d['ages'], d['curves']['min']['v']
    if not _numbers(values) or not _numbers(ages) or not len(values) == len(ages) >= 2:
        return None
    if not isinstance(best, list) or len(best) != 2 or not all(b in ages for b in best) or best[0] >= best[1]:
        return None
    return _story('ages', 'How Players Age', f'{best[0]} to {best[1]}',
                  'Roughly a player’s best years. Line: how minutes change with age', BOTH,
                  values=values, ages=ages, best=list(best))


def home_court(d):
    span = d['spans']['new']
    # one bar a season: the SuproLeague's row (`comp`) is left out, as in the average and in the page's chart
    rows = [r for r in _finished(d) if not r.get('comp') and r['s'] >= span['from']]
    values = [r['v'] for r in rows]
    if not _numbers([span['v'], span['e']]) or not _numbers(values):
        return None
    points = _whole(span['v'])
    if span['v'] - span['e'] <= 0 or points < 1:
        return None
    labels = [''] * len(rows)
    labels[0], labels[-1] = season_label(rows[0]['s']), season_label(rows[-1]['s'])
    return _story('bars', 'Home Court', f'+{points} point{"" if points == 1 else "s"}',
                  f'What playing at home is worth a game, since {season_label(span["from"])}', LEAGUE,
                  values=values, labels=labels, hot=[True] * len(rows))


def the_bonus(d):
    numbers, values = [f['k'] for f in d['fts']], [f['share'] for f in d['fts']]
    if not _numbers(values) or len(values) < 5 or numbers != list(range(1, len(numbers) + 1)):
        return None
    share = {f['k']: f['share'] for f in d['fts']}
    fourth, fifth = share[4], share[5]
    if fifth < 75 or fifth < 2 * fourth:      # the page's rule for its opening sentence (team_fouls.findings)
        return None
    ordinals = {1: '1st', 2: '2nd', 3: '3rd'}
    labels = [ordinals.get(k, f'{k}th') for k in share]
    labels[-1] += '+'
    return _story('bars', 'The Bonus', f'{_whole(fourth)}% → {_whole(fifth)}%',
                  'Team fouls that bring two free throws: 4th of the quarter, then 5th', LEAGUE,
                  values=values, labels=labels, hot=[k >= 5 for k in share])


def _surname(raw):
    """The surname of "SURNAME, FIRST" as the pages write it; '' when there is none.
    The special spellings of docs/names.js (OVERRIDES: LeDay, da Silva ...) are not applied."""
    words = (display_name(str(raw or '').partition(',')[0]) or '').split()
    # suffixes, which title case gets wrong (the rule of docs/names.js)
    suffixes = {'II': 'II', 'III': 'III', 'IV': 'IV', 'JR': 'Jr.', 'JR.': 'Jr.'}
    return ' '.join(suffixes.get(w.upper(), w) for w in words)


def fouls_drawn(d):
    most, span = d.get('most'), d.get('span')
    if not most or not span:
        return None
    players = most['players']
    values = [p['v'] for p in players]
    if len(players) != 5 or not _numbers([*values, most['avg'], most['min'], span['from'], span['to']]):
        return None
    surnames = [_surname(p['n']) for p in players]
    first, second = (f'{v:.1f}' for v in values[:2])
    if not all(surnames) or float(first) <= float(second) or values[0] <= most['avg']:
        return None
    seasons = f'{season_label(span["from"])} to {season_label(span["to"])}'
    return _story('bars', 'Fouls Drawn', f'{first} fouls',
                  f'Drawn per 40 minutes by {surnames[0]}, the most in any career',
                  f'Careers of {most["min"]:,}+ minutes, {seasons}. {LEAGUE}',
                  values=[*values, most['avg']], labels=[*surnames, 'Average'], hot=[True] * 5 + [False])


# page name -> (file under docs/data, its description)
STORIES = {
    'how-the-game-changed': ('league_history.json', game_changed),
    'how-players-age': ('aging.json', players_age),
    'home-court': ('home_court.json', home_court),
    'the-bonus': ('team_fouls/index.json', the_bonus),
    'fouls-drawn': ('fouls_drawn/index.json', fouls_drawn),
}


def site():
    return {'style': STYLE, 'kind': 'site', 'title': TITLE, 'subtitle': SUBTITLE, 'topics': TOPICS}


# ── Drawing ── (positions are in the picture's own pixels; `_xy` scales them up)

def _font(name, size, weight):
    font = ImageFont.truetype(os.path.join(ROOT, 'fonts', f'{name}.ttf'), size * SCALE)
    # Outfit varies in weight only, Inter also in optical size
    axes = [weight] if len(font.get_variation_axes()) == 1 else [min(32, max(14, size)), weight]
    font.set_variation_by_axes(axes)
    return font


def _xy(*values):
    return [v * SCALE for v in values]


def _width(draw, text, font):
    return draw.textlength(text, font=font) / SCALE


def _text(draw, x, y, text, font, colour, anchor='ls'):
    draw.text(_xy(x, y), text, font=font, fill=colour, anchor=anchor)


def _fit(draw, text, name, size, weight, width):
    """The largest font, `size` at most, in which `text` is no wider than `width`."""
    font = _font(name, size, weight)
    while _width(draw, text, font) > width:
        size -= 2
        font = _font(name, size, weight)
    return font


def _wrap(draw, text, font, width):
    lines = ['']
    for word in text.split():
        longer = f'{lines[-1]} {word}'.strip()
        if lines[-1] and _width(draw, longer, font) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def _fit_lines(draw, text, width):
    """(font, lines) of the sentence under the figure: two lines at most, none wider than `width`."""
    size = 36
    while True:
        font = _font('Inter', size, 500)
        lines = _wrap(draw, text, font, width)
        if len(lines) <= 2 and all(_width(draw, line, font) <= width for line in lines):
            return font, lines
        size -= 2


def age_labels(ages, best, x, w):
    """[(text, left, right)] of the labels under the ages: the best years first, then both ends where there is room."""
    font = _font('Inter', 22, 500)
    measure = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    last = len(ages) - 1
    kept, used = [], set()
    for i in (ages.index(best[0]), ages.index(best[1]), 0, last):
        text = f'age {ages[i]}' if i == 0 and ages[i] not in best else str(ages[i])
        width = _width(measure, text, font)
        left = x + w * i / last - (0 if i == 0 else width if i == last else width / 2)
        if i not in used and all(left > r + 8 or left + width < l - 8 for _, l, r in kept):
            kept.append((text, left, left + width))
            used.add(i)
    return sorted(kept, key=lambda label: label[1])


def _line_points(values, x, y, w, h):
    low, high = min(values), max(values)
    span = high - low or 1
    return [(x + w * i / (len(values) - 1), y + 10 + (h - 20) * (high - v) / span) for i, v in enumerate(values)]


def _draw_line(draw, spec, x, y, w, h):
    plot = h - 34
    points = _line_points(spec['values'], x, y, w, plot)
    draw.line([tuple(_xy(*p)) for p in points], fill=PURPLE, width=8 * SCALE, joint='curve')
    for px, py in (points[0], points[-1]):
        draw.ellipse(_xy(px - 11, py - 11, px + 11, py + 11), fill=TEXT)
    font = _font('Inter', 22, 500)
    _text(draw, x, y + h - 2, spec['labels'][0], font, MUTED)
    _text(draw, x + w, y + h - 2, spec['labels'][1], font, MUTED, 'rs')


def _draw_ages(draw, spec, x, y, w, h):
    plot = h - 34
    points = _line_points(spec['values'], x, y, w, plot)
    first, last = (spec['ages'].index(a) for a in spec['best'])
    draw.rectangle(_xy(points[first][0], y, points[last][0], y + plot), fill=BAND)
    draw.line([tuple(_xy(*p)) for p in points], fill=PURPLE, width=8 * SCALE, joint='curve')
    font = _font('Inter', 22, 500)
    for text, left, _ in age_labels(spec['ages'], spec['best'], x, w):
        _text(draw, left, y + h - 2, text, font, MUTED)


def bar_boxes(values, x, y, w, h):
    """([(left, top, right, bottom)] of the bars, the zero line's y): negative values hang below the zero line."""
    n = len(values)
    gap = 10 if n < 12 else 6
    width = (w - gap * (n - 1)) / n
    high, low = max(*values, 0), min(*values, 0)
    scale = h / (high - low or 1)
    zero = y + high * scale
    boxes = []
    for i, v in enumerate(values):
        left = x + i * (width + gap)
        boxes.append((left, zero - max(v, 0) * scale, left + width, zero - min(v, 0) * scale))
    return boxes, zero


def bar_labels(labels, boxes):
    """(font, [(text, x, anchor)]) of the labels under the bars. Where every bar has one, the font is small enough for
    each to stay within its bar; a lone wide label at an end lines up with the bar's outer edge, inside the chart."""
    measure = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    font = _font('Inter', 22, 500)
    if all(labels):
        widest = max(labels, key=lambda text: _width(measure, text, font))
        font = _fit(measure, widest, 'Inter', 22, 500, boxes[0][2] - boxes[0][0])
    placed = []
    for i, ((left, _, right, _), label) in enumerate(zip(boxes, labels)):
        if not label:
            continue
        wider = _width(measure, label, font) > right - left
        if wider and i == 0:
            placed.append((label, left, 'ls'))
        elif wider and i == len(boxes) - 1:
            placed.append((label, right, 'rs'))
        else:
            placed.append((label, (left + right) / 2, 'ms'))
    return font, placed


def _draw_bars(draw, spec, x, y, w, h):
    labelled = any(spec['labels'])
    boxes, zero = bar_boxes(spec['values'], x, y, w, h - (34 if labelled else 0))
    for (left, top, right, bottom), hot in zip(boxes, spec['hot']):
        radius = min(4, (right - left) / 2, (bottom - top) / 2)
        draw.rounded_rectangle(_xy(left, top, right, bottom), radius * SCALE, fill=PURPLE if hot else GREY)
    if min(spec['values']) < 0:
        draw.line(_xy(x, zero, x + w, zero), fill=MUTED, width=SCALE)
    font, labels = bar_labels(spec['labels'], boxes)
    for text, left, anchor in labels:
        _text(draw, left, y + h - 4, text, font, MUTED, anchor)


CHARTS = {'line': _draw_line, 'ages': _draw_ages, 'bars': _draw_bars}


def _draw_story(draw, spec):
    _text(draw, 60, 78, spec['page'].upper(), _font('Inter', 30, 600), PURPLE)
    _text(draw, 56, 232, spec['big'], _fit(draw, spec['big'], 'Outfit', 170, 800, 1080), TEXT)
    font, lines = _fit_lines(draw, spec['line'], 1080)
    y = 312
    for line in lines:
        _text(draw, 60, y, line, font, SOFT)
        y += 46
    CHARTS[spec['kind']](draw, spec, 60, y + 4, 1080, 548 - y - 4)
    _text(draw, 60, 602, TITLE, _font('Outfit', 26, 700), TEXT)
    _text(draw, 1140, 602, spec['source'], _font('Inter', 22, 400), MUTED, 'rs')


def _draw_site(draw, spec):
    _text(draw, W / 2, 262, spec['title'], _fit(draw, spec['title'], 'Outfit', 150, 800, 1080), TEXT, 'ms')
    _text(draw, W / 2, 362, spec['subtitle'], _fit(draw, spec['subtitle'], 'Inter', 42, 400, 1080), MUTED, 'ms')
    start, end = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (PURPLE, BLUE))
    left, right = 310 * SCALE, 890 * SCALE
    for px in range(left, right):
        t = (px - left) / (right - left - 1)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(start, end))
        draw.line([(px, 418 * SCALE), (px, 428 * SCALE)], fill=colour)
    topics = ' · '.join(spec['topics'])
    _text(draw, W / 2, 522, topics, _fit(draw, topics, 'Inter', 40, 500, 1080), SOFT, 'ms')


def draw(spec):
    """The picture of one description."""
    im = Image.new('RGB', (W * SCALE, H * SCALE), BG)
    canvas = ImageDraw.Draw(im)
    canvas.rectangle(_xy(0, 0, W, 10), fill=PURPLE)
    (_draw_site if spec['kind'] == 'site' else _draw_story)(canvas, spec)
    return im.resize((W, H), Image.LANCZOS)


# ── Files ──

def drawn_from(path):
    """The description a PNG was drawn from; None for a missing or damaged file, or one without it."""
    try:
        with Image.open(path) as im:
            im.load()      # a cut-off file still opens, and shows its text
            return json.loads(im.text['preview'])
    except (OSError, SyntaxError, ValueError, KeyError, AttributeError):
        return None


def save(spec, path):
    """Draw `spec` into `path`, with the description inside."""
    info = PngInfo()
    info.add_text('preview', json.dumps(spec))      # ASCII escapes
    tmp = f'{path}.tmp'
    try:
        draw(spec).save(tmp, format='PNG', pnginfo=info, optimize=True)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):      # a failed save: the nightly run would commit what is left
            os.remove(tmp)


def _update(spec, path):
    if drawn_from(path) != spec:
        save(spec, path)
        print(f'saved {path}')


def main(docs=DOCS):
    """Bring the pictures under `docs` up to date. A story without its data or finding keeps its old picture."""
    os.makedirs(os.path.join(docs, 'previews'), exist_ok=True)
    for name, (file, describe) in STORIES.items():
        try:
            with open(os.path.join(docs, 'data', file), encoding='utf-8') as f:
                spec = describe(json.load(f))
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
            print(f'WARNING {name}: cannot read {file} ({type(e).__name__}); the old picture stays')
            continue
        if spec is None:
            print(f'WARNING {name}: the finding does not hold in {file}; the old picture stays')
            continue
        _update(spec, os.path.join(docs, 'previews', f'{name}.png'))
    _update(site(), os.path.join(docs, 'og-image.png'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
