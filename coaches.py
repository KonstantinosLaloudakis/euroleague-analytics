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


def _norm(raw):
    return ' '.join((raw or '').strip().upper().split())


def key_map(raws):
    """normalised raw name -> key. Comma forms use `coach_key`; a no-comma name may be surname-first or
    first-name-first, so it takes the first candidate that is the key of a comma-form name in `raws`
    (else the first candidate, `coach_key`'s rule)."""
    names = {_norm(r) for r in raws if _norm(r)}
    known = {coach_key(n) for n in names if ',' in n}
    out = {}
    for n in names:
        if ',' in n:
            out[n] = coach_key(n)
            continue
        t = n.split()
        cands = [f'{t[0]}|{t[-1][:1]}' if len(t) > 1 else f'{t[0]}|']
        if len(t) > 1:
            cands += [f'{t[1]}|{t[0][:1]}', f'{t[-1]}|{t[0][:1]}']
        out[n] = next((k for k in cands if k in known), cands[0])
    return out


def display_names(raws, keys=None):
    """key -> display name: most common comma-form spelling as 'First Last', else most common spelling."""
    raws = [_norm(r) for r in raws if _norm(r)]
    keys = keys or key_map(raws)
    by_key = {}
    for raw in raws:
        by_key.setdefault(keys.get(raw) or coach_key(raw), Counter())[raw] += 1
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
