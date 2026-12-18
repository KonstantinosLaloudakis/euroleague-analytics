"""Pure helpers for the On/Off stint files (see build_onoff.py)."""

import re
from collections import defaultdict
from functools import lru_cache

STATS = ["2PM", "2PA", "3PM", "3PA", "FTM", "FTA",
         "OREB", "DREB", "AST", "STL", "BLK", "TOV"]
STAT_INDEX = {s: i for i, s in enumerate(STATS)}

# PLAYTYPE -> stats it adds to (attempts include makes)
PLAYTYPE_STATS = {
    "2FGM": ("2PM", "2PA"), "2FGA": ("2PA",),
    "3FGM": ("3PM", "3PA"), "3FGA": ("3PA",),
    "LAYUPMD": ("2PM", "2PA"), "DUNK": ("2PM", "2PA"), "LAYUPATT": ("2PA",),
    "2FGAB": ("2PA",), "3FGAB": ("3PA",),
    "FTM": ("FTM", "FTA"), "FTA": ("FTA",),
    "O": ("OREB",), "D": ("DREB",),
    "AS": ("AST",), "ST": ("STL",), "FV": ("BLK",), "TO": ("TOV",),
}


def stint_seconds(start_period, start_remaining, end_period, end_remaining):
    """Game seconds between two (period, seconds-remaining) clock readings.

    Quarters are 600 s, overtimes 300 s.
    """
    def elapsed(period, remaining):
        length = lambda p: 600 if p <= 4 else 300  # noqa: E731
        return sum(length(p) for p in range(1, period)) + length(period) - remaining
    return max(int(elapsed(end_period, end_remaining)
                   - elapsed(start_period, start_remaining)), 0)


def player_code(player_id):
    """'P000898' -> '000898'; '' / None -> None."""
    if not isinstance(player_id, str):
        return None
    pid = player_id.strip()
    if pid[:1] == "P":
        pid = pid[1:]
    return pid or None


def box_triples(events, player_index):
    """Flat [player, stat, count, ...] for events of players in `player_index`.

    `events` are (PLAYER_ID, PLAYTYPE); `player_index` maps career code
    ('000898') to the player's position. Rows without a known player (team
    rebounds, team turnovers) are skipped.
    """
    counts = defaultdict(int)
    for pid, pt in events:
        code = player_code(pid)
        if code is None or code not in player_index:
            continue
        for stat in PLAYTYPE_STATS.get((pt or "").strip(), ()):
            counts[(player_index[code], STAT_INDEX[stat])] += 1
    out = []
    for (p, s), c in sorted(counts.items()):
        out.extend((p, s, c))
    return out


@lru_cache(maxsize=None)
def norm_name(name):
    """Comparison key for player names: uppercase, whitespace collapsed,
    no spaces around commas ('ALSTON JR. , DERRICK' == 'ALSTON JR., DERRICK')."""
    s = re.sub(r"\s+", " ", str(name or "")).strip().upper()
    return re.sub(r"\s*,\s*", ",", s)


def resolve_codes(names, id_to_name, name_to_code):
    """Career code (or None) for each lineup name in one game.

    Event rows of the game (`id_to_name`: PLAYER_ID -> name) win when the name
    maps to exactly one id; otherwise fall back to `name_to_code`.
    """
    by_name = defaultdict(set)
    for pid, name in id_to_name.items():
        code = player_code(pid)
        if code:
            by_name[norm_name(name)].add(code)
    fallback = {norm_name(k): v for k, v in name_to_code.items()}
    out = {}
    for name in names:
        key = norm_name(name)
        ids = by_name.get(key, set())
        if len(ids) == 1:
            out[name] = next(iter(ids))
        else:
            out[name] = fallback.get(key)
    return out


def season_payload(season, game_stints, name_to_code):
    """Build the {S}.json payload.

    `game_stints`: iterable of (gamecode, stints, id_to_name) where `stints`
    come from `extract_stints_detailed` and `id_to_name` maps PLAYER_ID to the
    lineup-style name for that game's event rows.
    """
    players, keys = [], {}      # keys: code or ('n', normalised name) -> index
    name_to_code = {norm_name(k): v for k, v in name_to_code.items()}
    code_to_idx = {}
    cols = {k: [] for k in ("g", "ta", "tb", "a", "b", "pa", "pb", "poss", "sec", "gt")}
    box = []
    games = set()

    def index_of(name, code):
        key = code if code else ("n", norm_name(name))
        if key not in keys:
            keys[key] = len(players)
            players.append({"code": code, "name": name})
            if code:
                code_to_idx[code] = keys[key]
        return keys[key]

    for gc, stints, id_to_name in game_stints:
        if not stints:
            continue
        names = {n for s in stints for n in s["lineup_a"] + s["lineup_b"]}
        codes = resolve_codes(names, id_to_name, name_to_code)
        idx = {n: index_of(n, codes[n]) for n in sorted(names)}
        games.add(gc)
        for s in stints:
            cols["g"].append(int(gc))
            cols["ta"].append(s["team_a"])
            cols["tb"].append(s["team_b"])
            cols["a"].append(list(dict.fromkeys(idx[n] for n in s["lineup_a"])))
            cols["b"].append(list(dict.fromkeys(idx[n] for n in s["lineup_b"])))
            cols["pa"].append(int(round(s["pts_a"])))
            cols["pb"].append(int(round(s["pts_b"])))
            cols["poss"].append(round(float(s["poss"]), 2))
            cols["sec"].append(int(s["sec"]))
            cols["gt"].append(int(bool(s.get("gt", 0))))
            box.append(box_triples(s["events"], code_to_idx))
    return {"season": season, "games": len(games), "stats": list(STATS),
            "players": players, "stints": cols, "box": box}


def build_index(payloads):
    """index.json: seasons present and, per career code, seasons with stints."""
    seasons = sorted(p["season"] for p in payloads)
    players = defaultdict(set)
    for p in payloads:
        used = set()
        for side in ("a", "b"):
            for five in p["stints"][side]:
                used.update(five)
        for i in used:
            code = p["players"][i]["code"]
            if code:
                players[code].add(p["season"])
    return {"seasons": seasons,
            "players": {c: sorted(s) for c, s in sorted(players.items())}}
