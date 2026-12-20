"""Coach names per game (cached by fetch_coaches.py) and spelling normalisation."""
import json
import os
from collections import Counter

COACH_FIRST_SEASON = 2015


def _parts(raw):
    """(surname token, first-name token) of an upper-cased raw name, or None."""
    s = (raw or '').strip().upper()
    if not s:
        return None
    if ',' in s:
        sur, _, first = s.partition(',')
        sur, first = sur.split(), first.split()
        if not sur:
            return None
        return sur[0], (first[0] if first else '')
    toks = s.split()
    return toks[0], (toks[-1] if len(toks) > 1 else '')


def coach_key(raw):
    p = _parts(raw)
    if p is None:
        return None
    return f'{p[0]}|{p[1][:1]}'


def display_names(raws):
    """key -> display name: most common comma-form spelling as 'First Last', else most common spelling."""
    by_key = {}
    for raw in raws:
        k = coach_key(raw)
        if k:
            by_key.setdefault(k, Counter())[' '.join(raw.strip().upper().split())] += 1
    out = {}
    for k, cnt in by_key.items():
        commas = Counter({r: n for r, n in cnt.items() if ',' in r})
        if commas:
            sur, _, first = commas.most_common(1)[0][0].partition(',')
            out[k] = f'{first.strip()} {sur.strip()}'.title().strip()
        else:
            out[k] = cnt.most_common(1)[0][0].title()
    return out


def load_season(season, cache_dir='data_cache'):
    path = os.path.join(cache_dir, f'coaches_{season}.json')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {int(k): v for k, v in json.load(f).items()}


def coach_for(game, team):
    """Raw coach name of `team` in this cached game entry; None if unknown."""
    if team == game.get('a'):
        raw = game.get('ca')
    elif team == game.get('b'):
        raw = game.get('cb')
    else:
        return None
    return raw.strip() if raw and raw.strip() else None
