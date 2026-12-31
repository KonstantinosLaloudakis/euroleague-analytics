"""League averages of every season and what the page How the Game Changed says about them (pure functions).

Games: regular season and Top 16. Rates are sums over the season (all makes over all tries), not averages of games.
"""
import math

from game_pace import FTA_WEIGHT, OT_MINUTES, REGULAR_PHASES, REGULATION_MINUTES
from season_config import FIRST_SEASON, season_label
from seasons import shown

LINE_MOVED = 2010           # first season with the three-point line at 6.75 m
LONG_MINUTES = 30
ON_COURT = 5
SPLIT_RANGE = (0.05, 0.95)  # outside it one side did nearly all of the rise, and "the rest" would say nothing
DECIMALS = 5                # of the rows; with 3, rounding again for the page turns 75.2496 into 75.3
GAME = ['season', 'gamecode']
NAMED_GAPS = 5              # games an error about missing totals names


# ── Season rows ──────────────────────────────────────────────────────────────

def season_rows(pg, totals, pace_league, current):
    """One row per season with games, oldest first. pg = player-games of all seasons, totals = `team_totals.frame`,
    pace_league = `league` of pace.json, whose points, pace and rating replace those worked out here.

    current = the season being played, or None: it leaves out games without team totals, and takes pace.json's numbers
    only when they are of as many games as its row (the play-by-play behind them can be a night late). In every other
    season a game without totals is a ValueError, and so is one pace.json lacks although it has play-by-play;
    `seasons` of the error = all seasons with either."""
    games = pg[pg['phase'].isin(REGULAR_PHASES)]
    box = games.assign(n30=games['minutes'] >= LONG_MINUTES).groupby(GAME + ['team'], as_index=False)[['minutes', 'n30']].sum()
    if totals.empty:        # its columns have no type to merge on
        totals = totals.astype({'season': 'int64', 'gamecode': 'int64'})
    box = box.merge(totals, on=GAME + ['team'], how='left')
    gaps = box[box['pts'].isna()]
    pace = {r['season']: r for r in pace_league}
    _check_complete(gaps[gaps['season'] != current],
                    [int(s) for s in sorted(box['season'].unique()) if s >= FIRST_SEASON and s != current and s not in pace])
    box = box[~box.set_index(GAME).index.isin(gaps.set_index(GAME).index)]

    rows = []
    for s, season in box.groupby('season'):
        s = int(s)
        row = {k: v if k in ('s', 'gp') else round(float(v), DECIMALS) for k, v in _season_row(s, season).items()}
        if s in pace and (s != current or pace[s]['games'] == row['gp']):
            row.update(pts=pace[s]['pts_per_game'], pace=pace[s]['pace'], ortg=pace[s]['ortg'])
        rows.append(row)
    return rows


def _check_complete(gaps, lacking):
    """ValueError for team-games without totals (`gaps`) or seasons pace.json lacks (`lacking`)."""
    found = sorted(set(zip(gaps['season'], gaps['gamecode'])))
    problems = []
    if found:
        named = ', '.join(f'{s} game {gc}' for s, gc in found[:NAMED_GAPS])
        more = f' and {len(found) - NAMED_GAPS} more' if len(found) > NAMED_GAPS else ''
        problems.append(f'no team totals for {named}{more}')
    if lacking:
        problems.append(f"pace.json lacks {', '.join(map(str, lacking))}")
    if problems:
        e = ValueError('; '.join(problems))
        e.seasons = sorted({int(s) for s, _ in found} | set(lacking))
        raise e


def _season_row(s, box):
    """The season's numbers from its team-games."""
    n = len(box)
    t = box.drop(columns=GAME + ['team']).sum()
    fga = box['fg2a'] + box['fg3a']
    possessions = fga + FTA_WEIGHT * box['fta'] - box['oreb'] + box['tov']
    by_game = box.assign(possessions=possessions).groupby('gamecode').agg(
        possessions=('possessions', 'mean'), minutes=('minutes', 'max'))
    overtimes = ((by_game['minutes'] / ON_COURT - REGULATION_MINUTES) / OT_MINUTES).round().clip(lower=0)
    pace = by_game['possessions'] * REGULATION_MINUTES / (REGULATION_MINUTES + OT_MINUTES * overtimes)
    return {
        's': s, 'gp': len(by_game), 'pts': t['pts'] / n, 'pace': pace.mean(), 'ortg': 100 * t['pts'] / possessions.sum(),
        'fg2': 100 * t['fg2m'] / t['fg2a'], 'fg3': 100 * t['fg3m'] / t['fg3a'], 'ft': 100 * t['ftm'] / t['fta'],
        'sh3': 100 * t['fg3a'] / fga.sum(), 'ftr': 100 * t['fta'] / fga.sum(),
        'reb': t['reb'] / n, 'ast': t['ast'] / n, 'astp': 100 * t['ast'] / (t['fg2m'] + t['fg3m']),
        'tov': t['tov'] / n, 'tovp': 100 * t['tov'] / possessions.sum(),
        'stl': t['stl'] / n, 'blk': t['blk'] / n, 'pf': t['pf'] / n, 'n30': t['n30'] / n,
    }


def scoring_split(a, b):
    """The share (0 to 1) of the change in points from season row `a` to `b` that is points per possession; the rest is
    the number of possessions."""
    efficiency = math.log(b['ortg'] / a['ortg'])
    return efficiency / (efficiency + math.log(b['pace'] / a['pace']))


# ── Findings ─────────────────────────────────────────────────────────────────

def findings(rows):
    """{'lede', 'parts': {key: {'title', 'text', 'note'}}} of the completed season rows, oldest first.

    Each part compares the first and the last of them, as shown with one decimal. When what its title says does not
    hold, a neutral title and text take its place."""
    first, last = rows[0], rows[-1]
    then, now = season_label(first['s']), season_label(last['s'])

    def ends(key):
        return shown(first[key]), shown(last[key])

    def plain(label, key, unit=''):
        a, b = ends(key)
        return f'{label}: {a}{unit} in {then}, {b}{unit} in {now}.'

    def lowest(key):
        """(the season row with the smallest value, whether both ends are above it)"""
        low = min(rows, key=lambda r: r[key])
        return low, all(v > shown(low[key]) for v in ends(key))

    def part(holds, title, text, neutral_title, neutral_text, note=None, card=None):
        """`card` = the note of the finding's picture, where `note` is too long for two lines there."""
        return {'title': title if holds else neutral_title, 'text': text if holds else neutral_text, 'note': note,
                **({'card': card} if card else {})}

    parts = {}
    a, b = ends('sh3')
    threes = b > a
    parts['threes'] = part(
        threes, 'The three-point era', f'Threes grew from {a}% of all shots in {then} to {b}% in {now}.',
        'Threes', plain('Threes, share of all shots', 'sh3', '%'), _line_note(rows), _line_card(rows))

    (a, b), (low, holds) = ends('pts'), lowest('pts')
    note = None
    # both sides of the product have to be up, or "the rest is more possessions" is not true
    if holds and last['ortg'] > low['ortg'] and last['pace'] > low['pace']:
        split = scoring_split(low, last)
        if SPLIT_RANGE[0] < split < SPLIT_RANGE[1]:
            note = (f"About {int(split * 10 + 0.5) * 10}% of the rise since {season_label(low['s'])} is better scoring per "
                    'possession; the rest is more possessions.')
    parts['scoring'] = part(
        holds, 'Scoring: down, then up',
        f"Teams scored {a} points a game in {then}, {shown(low['pts'])} in {season_label(low['s'])}, the fewest of any "
        f'completed season, and {b} in {now}.',
        'Scoring', plain('Points a team a game', 'pts'), note)

    (a, b), (low, holds) = ends('pace'), lowest('pace')
    parts['pace'] = part(
        holds, 'Slower, then faster again',
        f"Teams had {a} possessions per 40 minutes in {then}, {shown(low['pace'])} in {season_label(low['s'])}, the "
        f'fewest of any completed season, and {b} in {now}.',
        'Pace', plain('Possessions per 40 minutes', 'pace'))

    (two_a, two_b), (ft_a, ft_b), (tov_a, tov_b) = ends('fg2'), ends('ft'), ends('tovp')
    parts['shooting'] = part(
        two_b > two_a and ft_b > ft_a and tov_b < tov_a, 'Better shooting, fewer mistakes',
        f'Two-pointers went in {two_a}% of the time in {then} and {two_b}% in {now}, free throws {ft_a}% and {ft_b}%. '
        f'Turnovers fell from {tov_a} to {tov_b} per 100 possessions.',
        'Shooting and turnovers', ' '.join((plain('Two-point percentage', 'fg2', '%'),
                                            plain('Free-throw percentage', 'ft', '%'),
                                            plain('Turnovers per 100 possessions', 'tovp'))))

    a, b = ends('ftr')
    parts['line'] = part(
        b < a, 'Fewer trips to the line', f'Teams tried {a} free throws per 100 shots in {then} and {b} in {now}.',
        'Free throws', plain('Free throws tried per 100 shots', 'ftr'))

    a, b = ends('astp')
    assists = b > a
    parts['assists'] = part(
        assists, 'More baskets come from a pass', f'{a}% of baskets came with an assist in {then}, {b}% in {now}.',
        'Assists', plain('Baskets with an assist', 'astp', '%'),
        'Part of the rise may come from scorers giving assists more freely. The box scores cannot tell the two apart.'
        if assists else None)

    a, b = ends('n30')
    parts['stars'] = part(
        b < a, 'Stars play less',
        f'A team had {a} players a game with {LONG_MINUTES} minutes or more in {then}, and {b} in {now}.',
        'Long minutes', plain(f'Players a team a game with {LONG_MINUTES} minutes or more', 'n30'))

    lede = f'League averages of every EuroLeague season since {then}.'
    if threes and assists:
        (a, b), (c, d) = ends('sh3'), ends('astp')
        lede = (f'From {then} to {now}, threes went from {a}% to {b}% of all shots, and baskets with an assist from '
                f'{c}% to {d}%.')
    return {'lede': lede, 'parts': parts}


def _line_move(rows):
    """(share of threes before the line's move and in its season, as shown) where it fell; else None."""
    share = {r['s']: shown(r['sh3']) for r in rows}
    old, new = share.get(LINE_MOVED - 1), share.get(LINE_MOVED)
    return None if old is None or new is None or new >= old else (old, new)


def _line_card(rows):
    moved = f'The three-point line moved to 6.75 m for {season_label(LINE_MOVED)}'
    fall = _line_move(rows)
    return f'{moved}: threes fell from {fall[0]}% to {fall[1]}% of shots.' if fall else f'{moved}.'


def _line_note(rows):
    """The date of the line's move, and what the share of threes did where the numbers show a fall and a recovery."""
    note = f'The three-point line moved from 6.25 m to 6.75 m for {season_label(LINE_MOVED)}.'
    fall = _line_move(rows)
    if fall is None:
        return note
    old, new = fall
    back = next((r['s'] for r in rows if r['s'] > LINE_MOVED and shown(r['sh3']) > old), None)
    if back is None:
        return note
    return (f'{note} Threes fell from {old}% to {new}% of shots that season and were back above the old level in '
            f'{season_label(back)}.')
