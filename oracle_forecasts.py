"""Which Oracle forecast counts for a round.

mvp_oracle.py writes oracle_forecast_round_{T}{suffix}.json (in outputs/rounds/), where T is the
round forecast and the suffix (_R{N}) is the round the pipeline was on when it
ran. CI runs several times a week, so a round can get a forecast before it
starts and more while it is being played.

The rule: a round's official forecast is the one made before the round
started, i.e. the earliest-issued file for that round. The accuracy tracker
grades only that file. The site shows it too, except that games not yet played
take the newest forecast's numbers (mid-round runs only forecast games that
have not been played, so nothing is forecast after the fact).
"""
import json
import os
import re
from collections import Counter

from round_files import ROUNDS_DIR

FORECAST_RE = re.compile(r'^oracle_forecast_round_(\d+)(?:_R(\d+))?(?:_ml)?\.json$')


def round_to_forecast(games_played, rounds, dates, played, today):
    """The round the next forecast is for: the current round while it still has games to
    come, else the one after it.

    games_played: games played per team; the current round is the most common count, the
    lower one on a tie (half of a round played). rounds / dates: {game code: round / date}
    of the schedule; played: codes of played games. A postponed game, dated after the next
    round has started, does not hold the round back, and neither does one whose date passed.
    """
    counts = Counter(g for g in games_played if g > 0)
    if not counts:
        return 1
    current = min(g for g, n in counts.items() if n == max(counts.values()))
    next_start = min((dates[c] for c, r in rounds.items() if r == current + 1 and c in dates), default=None)
    to_come = [dates[c] for c, r in rounds.items() if r == current and c not in played and c in dates]
    if any(d >= today and (next_start is None or d < next_start) for d in to_come):
        return current
    return current + 1


def forecast_files(root=ROUNDS_DIR):
    """{target round: [paths, earliest issued first]}.

    Files without an _R{N} suffix (older naming) count as issued earliest.
    """
    rounds = {}
    for name in os.listdir(root) if os.path.isdir(root) else []:
        m = FORECAST_RE.match(name)
        if not m:
            continue
        target = int(m.group(1))
        issued = int(m.group(2)) if m.group(2) else -1
        rounds.setdefault(target, []).append((issued, name))
    return {t: [os.path.join(root, n) for _, n in sorted(files)]
            for t, files in rounds.items()}


def official_forecasts(root=ROUNDS_DIR):
    """{target round: path of its pre-round (earliest-issued) forecast}."""
    return {t: paths[0] for t, paths in forecast_files(root).items()}


def played_pairs(results):
    """(home, away) pairs of played games from mvp_game_results rows."""
    return {(r['LocalTeam'], r['RoadTeam']) for r in results
            if (r.get('LocalScore') or 0) > 0 or (r.get('RoadScore') or 0) > 0}


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def display_forecast(root=ROUNDS_DIR, played=frozenset()):
    """(forecast dict, target round) for the site, or (None, None).

    The latest round's pre-round forecast, with each game not yet played
    taking its prediction from the newest forecast that has it.
    """
    files = forecast_files(root)
    if not files:
        return None, None
    target = max(files)
    paths = files[target]
    data = _load(paths[0])
    newer = [_load(p) for p in reversed(paths[1:])]  # newest first
    preds = []
    for pred in data.get('predictions', []):
        pair = (pred.get('Local'), pred.get('Road'))
        if pair not in played:
            for later in newer:
                match = next((p for p in later.get('predictions', [])
                              if (p.get('Local'), p.get('Road')) == pair), None)
                if match:
                    pred = match
                    break
        preds.append(pred)
    data['predictions'] = preds
    return data, target
