"""Coach names per game (cached by fetch_coaches.py) and spelling normalisation.

The league's game header spells a coach many ways ("OBRADOVIC, ZELIMIR", "ZELIMIR OBRADOVIC", "OBRAOVIC, ZELIMIR").
`resolve` turns every raw spelling into one identity key:
  1. `key_map`: (surname, first initial) from the comma form; a no-comma name takes the candidate key that some
     comma-form spelling also has (either name order), else the surname-first rule;
  2. keys that coach the same team in the same season merge when their surnames share a token or are within a
     small edit distance (typos), the key with the most games naming the group;
  3. `ALIASES` (reviewed by hand) for what the rules cannot see, `NO_MERGE` for pairs step 2 must not join. `coach_report` lists every merge for review.
"""
import json
import os
from collections import Counter
from itertools import combinations

COACH_FIRST_SEASON = 2015

# Reviewed: normalised raw name or key -> canonical key, for spellings the rules above cannot join.
ALIASES = {
    'ZELIMIR|O': 'OBRADOVIC|Z',     # "ZELIMIR, OBRADOVIC" and "ZELIMIR OBRADOVIC" (ULK 2015-16)
    'PHILIPPE|H': 'HERVE|P',        # "PHILIPPE HERVE" next to "HERVE PHILIPPE" (LMG 2015-16), no comma form
    'ALONSO|A': 'ALONSO|S',         # Alfonso "Sito" Alonso (BAS 2016-17 as "ALONSO, ALFONSO", BAR 2017-18 as "SITO")
    'JESUS|M': 'MATEO|C',           # "JESUS, MATEO" (MAD 2020-21) is Chus Mateo
}

# Reviewed: key pairs the same-team-season rule must never join (different coaches with similar surnames).
NO_MERGE = {
    frozenset({'JOVANOVIC|V', 'IVANOVIC|D'}),   # Vladimir Jovanovic and Dusko Ivanovic (RED 2022-23)
}

# Reviewed: key -> display name, where the most common spelling is not the name the coach is known by.
DISPLAY_NAMES = {
    'ATAMAN|E': 'Ergin Ataman',     # "ATAMAN, HALIL ERGIN"
    'BLATT|D': 'David Blatt',       # "BLATT, DAVID MICHAEL"
    'PASCUAL|X': 'Xavi Pascual',    # "PASCUAL VIVES, XAVIER"
    'OBRADOVIC|Z': 'Zeljko Obradovic',  # mostly "OBRADOVIC, ZELIMIR" (his given name), known as Zeljko
    'PITINO|R': 'Rick Pitino',      # "PITINO, RICHARD ANDREW"
    'PARKER|T': 'TJ Parker',        # "PARKER, TJ" / "PARKER, TERENCE JONATHAN"
    'ERNAK|B': 'Selcuk Ernak',      # "ERNAK, BURAK SELCUK"
    'ALONSO|S': 'Sito Alonso',      # "ALONSO, ALFONSO" / "ALONSO, SITO"
    'CAKI|A': 'Ahmet Caki',         # "CAKI, AHMET ARIF"
    'DJORDJEVIC|S': 'Sasa Djordjevic',  # Aleksandar "Sasa" Djordjevic
}

SHARED_TOKEN_MIN = 4    # surname tokens shorter than this ("DE", "LA") never join two keys on their own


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


def _alias(key):
    seen = set()
    while key in ALIASES and key not in seen:
        seen.add(key)
        key = ALIASES[key]
    return key


def key_map(raws):
    """normalised raw name -> key. Comma forms use `coach_key`; a no-comma name may be surname-first or
    first-name-first, so it takes the first candidate (surname = first token with the last or second token as
    first name, then surname = second or last token) that is the key of a comma-form name in `raws`, else
    `coach_key`'s rule. `ALIASES` apply to raw names and keys."""
    names = {_norm(r) for r in raws if _norm(r)}
    known = {_alias(coach_key(n)) for n in names if ',' in n}
    out = {}
    for n in names:
        if n in ALIASES:
            out[n] = _alias(ALIASES[n])
            continue
        if ',' in n:
            out[n] = _alias(coach_key(n))
            continue
        t = n.split()
        cands = [coach_key(n)]
        if len(t) > 1:
            cands += [f'{t[0]}|{t[1][:1]}', f'{t[1]}|{t[0][:1]}', f'{t[-1]}|{t[0][:1]}']
        cands = [_alias(k) for k in cands]
        out[n] = next((k for k in cands if k in known), cands[0])
    return out


def _display(raw, key):
    """'First Last' from one spelling: comma forms swap; a no-comma surname-first name moves the surname last."""
    if ',' in raw:
        sur, _, first = raw.partition(',')
        return ' '.join(f'{first.strip()} {sur.strip()}'.split()).title()
    t = raw.split()
    sur, _, initial = key.partition('|')
    if len(t) > 1 and t[0] == sur:
        firsts = [i for i in range(1, len(t)) if initial and t[i].startswith(initial)]
        cut = firsts[-1] if firsts else len(t) - 1
        t = t[cut:] + t[:cut]
    return ' '.join(t).title()


def display_names(raws, keys=None):
    """key -> display name: `DISPLAY_NAMES`, else the most common comma-form spelling as 'First Last', else the
    most common spelling (surname moved last)."""
    raws = [_norm(r) for r in raws if _norm(r)]
    keys = keys or key_map(raws)
    by_key = {}
    for raw in raws:
        by_key.setdefault(keys.get(raw) or coach_key(raw), Counter())[raw] += 1
    out = {}
    for k, cnt in by_key.items():
        if k in DISPLAY_NAMES:
            out[k] = DISPLAY_NAMES[k]
            continue
        commas = Counter({r: n for r, n in cnt.items() if ',' in r})
        best = (commas or cnt).most_common(1)[0][0]
        out[k] = _display(best, k)
    return out


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _surname_tokens(keys):
    """key -> surname tokens seen for it (the key's surname plus every token before the comma)."""
    out = {}
    for raw, k in keys.items():
        toks = out.setdefault(k, {k.split('|')[0]})
        if ',' in raw:
            toks.update(raw.partition(',')[0].split())
    return out


def same_coach(a, b, tokens=None):
    """Whether keys `a` and `b`, seen with the same team in the same season, are one coach: their surnames share
    a token (of SHARED_TOKEN_MIN+ letters) or are within edit distance 2 (1 when either is under 6 letters)."""
    sa, sb = a.split('|')[0], b.split('|')[0]
    ta = (tokens or {}).get(a, {sa})
    tb = (tokens or {}).get(b, {sb})
    if any(len(x) >= SHARED_TOKEN_MIN for x in ta & tb):
        return True
    return levenshtein(sa, sb) <= (2 if min(len(sa), len(sb)) >= 6 else 1)


def resolve(records):
    """records = (season, team, raw name) per team per game. Returns (keys, names, merges): keys = normalised raw
    name -> canonical key, names = canonical key -> display name, merges = [(key, canonical key, [(season,
    team), ...] where the two met)] for every key merged into another by the same-team-season rule."""
    recs = [(s, t, _norm(r)) for s, t, r in records if _norm(r)]
    raws = [r for _, _, r in recs]
    base = key_map(raws)
    games = Counter(base[r] for _, _, r in recs)
    tokens = _surname_tokens(base)
    by_ts = {}
    for s, t, r in recs:
        by_ts.setdefault((s, t), set()).add(base[r])
    parent = {k: k for k in games}
    members = {k: {k} for k in games}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    met = {}
    for ts in sorted(by_ts):
        for a, b in combinations(sorted(by_ts[ts]), 2):
            if not same_coach(a, b, tokens):
                continue
            ra, rb = find(a), find(b)
            if ra != rb:
                if any(frozenset({x, y}) in NO_MERGE for x in members[ra] for y in members[rb]):
                    continue    # reviewed: two different coaches
                parent[ra] = rb
                members[rb] |= members.pop(ra)
            met.setdefault(a, []).append((ts, b))
            met.setdefault(b, []).append((ts, a))
    groups = {}
    for k in games:
        groups.setdefault(find(k), []).append(k)
    canon = {}
    for members in groups.values():
        head = min(members, key=lambda k: (-games[k], k))
        for k in members:
            canon[k] = head
    keys = {r: canon[k] for r, k in base.items()}
    merges = []
    for k in sorted(canon):
        if canon[k] != k:
            merges.append((k, canon[k], sorted({ts for ts, _ in met.get(k, [])})))
    return keys, display_names(raws, keys), merges


def coach_report(records):
    """Lines for a human check of the coach identities: every merge, then keys with under 3 games that share a
    team-season with another key (interim coaches or a spelling the rules missed), then pairs of keys with
    similar surnames and the same initial that never share a team-season."""
    recs = [(s, t, _norm(r)) for s, t, r in records if _norm(r)]
    keys, names, merges = resolve(recs)
    base = key_map([r for _, _, r in recs])
    games, base_games = Counter(), Counter()
    spell = {}
    by_ts = {}
    for s, t, r in recs:
        games[keys[r]] += 1
        base_games[base[r]] += 1
        spell.setdefault(base[r], Counter())[r] += 1
        by_ts.setdefault((s, t), Counter())[keys[r]] += 1
    lines = [f'{len(games)} coaches from {len(recs)} team-games; {len(merges)} merge(s) by the same-team-season rule',
             '', 'Merged (key -> canonical, where they met, spellings):']
    for k, c, where in merges:
        ts = ', '.join(f'{t} {s}' for s, t in where)
        sp = '; '.join(f'{r} x{n}' for r, n in spell[k].most_common())
        lines.append(f'  {k} ({base_games[k]} g) -> {c} [{names[c]}] at {ts}: {sp}')
    lines += ['', 'Aliases (reviewed, coaches.ALIASES):']
    for k, c in sorted(ALIASES.items()):
        n = sum(cnt for r, cnt in Counter(r for _, _, r in recs).items() if r == k or coach_key(r) == k)
        lines.append(f'  {k} -> {c} [{names.get(c, "?")}]: {n} team-game(s) in the cache')
    lines += ['', 'Check: under 3 games, sharing a team-season with another coach:']
    for (s, t), cnt in sorted(by_ts.items()):
        for k, n in sorted(cnt.items()):
            if games[k] < 3 and len(cnt) > 1:
                others = ', '.join(f'{names[o]} ({cnt[o]})' for o in sorted(cnt) if o != k)
                lines.append(f'  {s} {t}: {names[k]} [{k}] {games[k]} g total, here {n}; with {others}')
    lines += ['', 'Check: similar surnames, same initial, never in the same team-season:']
    ks = sorted(games)
    for a, b in combinations(ks, 2):
        sa, fa = a.split('|')
        sb, fb = b.split('|')
        if fa == fb and levenshtein(sa, sb) <= 2:
            lines.append(f'  {names[a]} [{a}] {games[a]} g / {names[b]} [{b}] {games[b]} g')
    return lines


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
