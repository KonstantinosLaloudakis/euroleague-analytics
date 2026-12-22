"""Playoff bracket from the season's game results and the league's schedule (used by export_dashboard_data.py).

The schedule names rounds PI (play-in), PO (quarterfinals) and FF (Final Four: semifinals, final and, in some
seasons, a third-place game). Which Final Four game is which follows from who plays: never from its code or date.
"""
from datetime import datetime
import xml.etree.ElementTree as ET

RS_GAMES = 380          # playoff game codes start after the regular season's
QF_WINS = 3             # best of five
PHASES = {'PI': 'PI', 'PO': 'QF', 'QF': 'QF', 'FF': 'FF', 'SF': 'FF', 'F': 'FF'}
DATE_FORMATS = ('%b %d, %Y', '%Y-%m-%d')


def schedule_info(xml_path):
    """{gamecode: {'round': str, 'date': str}} from the official schedule XML; {} when it cannot be read."""
    try:
        items = ET.parse(xml_path).getroot().findall('item')
    except (OSError, ET.ParseError):
        return {}
    info = {}
    for item in items:
        code = (item.findtext('gamecode') or '').strip().split('_')[-1]
        if code.isdigit():
            info[int(code)] = {'round': (item.findtext('round') or '').strip(),
                               'date': (item.findtext('date') or '').strip()}
    return info


def parse_date(text):
    """datetime of a schedule date ("Apr 21, 2026") or an ISO date; None for anything else."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(str(text or '').strip(), fmt)
        except ValueError:
            continue
    return None


def newest_first(games):
    """Games (or recaps) with `date` and `gamecode`, newest first; games without a readable date last."""
    return sorted(games, key=lambda g: (parse_date(g.get('date')) or datetime.min, g.get('gamecode') or 0),
                  reverse=True)


def _phase(gc, info):
    """'PI', 'QF' or 'FF' for a playoff game code; '' when unknown."""
    known = PHASES.get((info.get(gc) or {}).get('round'))
    if known:
        return known
    # A schedule read before the playoffs were announced has no such games. League codes for 20 teams:
    # 381-383 play-in, 384-403 quarterfinals (four best-of-five series), then the Final Four.
    return 'PI' if gc <= 383 else 'QF' if gc <= 403 else 'FF'


def format_game(g):
    """Playoff game as written to dashboard.json."""
    return {k: g[k] for k in ('gamecode', 'home', 'away', 'home_score', 'away_score', 'winner', 'date')}


def _between(games, team_a, team_b):
    """First game between two known teams, or None."""
    if not team_a or not team_b:
        return None
    return next((g for g in games if {g['home'], g['away']} == {team_a, team_b}), None)


def build_playoff_results(game_results, seeded_teams, gc_info):
    """The bracket so far: {'play_in', 'qf', 'sf', 'final'}, or None before the first playoff game.

    game_results: rows with GameCode, LocalTeam, RoadTeam, LocalScore, RoadScore, Winner
    seeded_teams: top ten teams (`team`) in official standings order
    gc_info:      from schedule_info(); {} or stale is fine, rounds then follow from the game codes
    """
    games = []
    for g in game_results:
        gc = int(g.get('GameCode') or 0)
        if gc > RS_GAMES and (g.get('LocalScore') or 0) > 0:
            games.append({'gamecode': gc, 'home': g['LocalTeam'], 'away': g['RoadTeam'],
                          'home_score': int(g['LocalScore']), 'away_score': int(g['RoadScore']),
                          'winner': g['Winner'], 'phase': _phase(gc, gc_info),
                          'date': (gc_info.get(gc) or {}).get('date', '')})
    if not games:
        return None
    games.sort(key=lambda g: g['gamecode'])
    by_phase = {p: [g for g in games if g['phase'] == p] for p in ('PI', 'QF', 'FF')}
    seeds = [t['team'] for t in seeded_teams[:10]]
    seeds += [None] * (10 - len(seeds))

    play_in = {'game_a': None, 'game_b': None, 'game_c': None}
    for g in by_phase['PI']:
        teams = {g['home'], g['away']}
        slot = 'game_a' if teams == set(seeds[6:8]) else 'game_b' if teams == set(seeds[8:10]) else 'game_c'
        play_in[slot] = format_game(g)

    seed7 = play_in['game_a'] and play_in['game_a']['winner']
    seed8 = play_in['game_c'] and play_in['game_c']['winner']
    qf, placed = {}, 0
    for label, higher, lower in (('1v8', seeds[0], seed8), ('2v7', seeds[1], seed7),
                                 ('3v6', seeds[2], seeds[5]), ('4v5', seeds[3], seeds[4])):
        series = [g for g in by_phase['QF'] if {g['home'], g['away']} == {higher, lower}]
        wins = [sum(g['winner'] == t for g in series) for t in (higher, lower)]
        qf[label] = {'games': [format_game(g) for g in series], 'series': wins,
                     'higher_seed': higher, 'lower_seed': lower,
                     'winner': higher if wins[0] >= QF_WINS else lower if wins[1] >= QF_WINS else None}
        placed += len(series)
    if placed < len(by_phase['QF']):
        print(f"  [WARN] {len(by_phase['QF']) - placed} quarterfinal game(s) match no pair of seeds")

    sf1 = _between(by_phase['FF'], qf['1v8']['winner'], qf['4v5']['winner'])
    sf2 = _between(by_phase['FF'], qf['2v7']['winner'], qf['3v6']['winner'])
    final = _between(by_phase['FF'], sf1 and sf1['winner'], sf2 and sf2['winner'])
    return {
        'play_in': play_in,
        'qf': qf,
        'sf': {'sf1': sf1 and format_game(sf1), 'sf2': sf2 and format_game(sf2)},
        'final': {'game': final and format_game(final), 'winner': final and final['winner']},
    }
