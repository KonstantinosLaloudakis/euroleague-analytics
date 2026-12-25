"""Local Players: how much of the EuroLeague is played by players born in their club's country (pure functions).

`pg` = player-games, `people` = `origins.load`. Local = born in one of the club's countries (`origins.CLUBS`); by
nationality = the same with the player's nationality. A share is over the minutes (or points) of the players whose
country is known. All games count, also the annulled ones, as for all player numbers.
"""
import origins


def tag(pg, people):
    """The rows with minutes, with `birth` and `nat` (None = unknown), `local` and `local_nat`. ValueError (`seasons` =
    where) for a club without a country."""
    rows = pg[pg['minutes'] > 0]
    new = rows[~rows['team'].isin(origins.CLUBS)]
    if not new.empty:
        e = ValueError(f"no country in origins.py for {', '.join(sorted(set(new['team'])))}")
        e.seasons = sorted(int(s) for s in set(new['season']))
        raise e
    pairs = [people.get(c, (None, None)) for c in rows['player_id']]
    return rows.assign(
        birth=[b for b, _ in pairs], nat=[n for _, n in pairs],
        local=[b in origins.CLUBS[t] for (b, _), t in zip(pairs, rows['team'])],
        local_nat=[n in origins.CLUBS[t] for (_, n), t in zip(pairs, rows['team'])])


def _share(rows, local='local', country='birth', value='minutes'):
    """Local part of `value` among the players whose `country` is known; None when there are none. Not rounded."""
    known = rows[rows[country].notna()]
    total = known[value].sum()
    return float(known.loc[known[local], value].sum() / total) if total else None


def _round(x):
    return None if x is None else round(x, 3)


def _clubs(rows, season, finishes):
    """The season's clubs by place: minutes share by birth, equal shares in the same place."""
    teams = {t: g for t, g in rows.groupby('team')}
    shares = {t: _share(g) for t, g in teams.items()}
    shares = {t: b for t, b in shares.items() if b is not None}
    level = {t: round(b, 9) for t, b in shares.items()}           # equal but for floating-point noise
    place = {t: sum(other > x for other in level.values()) + 1 for t, x in level.items()}
    return [{'s': season, 't': t, 'b': _round(shares[t]), 'n': _round(_share(teams[t], 'local_nat', 'nat')),
             'p': _round(_share(teams[t], value='pts')), 'k': place[t], 'of': len(shares), 'f': finishes[season, t]}
            for t in sorted(shares, key=lambda t: (place[t], t))]


def _origins(rows):
    """[[birth country, share of the known minutes]], most first."""
    minutes = rows.groupby('birth')['minutes'].sum()
    total = minutes.sum()
    return [[c, _round(float(m / total))] for c, m in sorted(minutes.items(), key=lambda x: (-x[1], x[0]))]


def _players(rows):
    """One row per season, club and player: name (the latest), minutes, points, birth country, nationality."""
    return rows.groupby(['season', 'team', 'player_id'], as_index=False, dropna=False).agg(
        name=('player_name', 'last'), minutes=('minutes', 'sum'), pts=('pts', 'sum'), birth=('birth', 'first'),
        nat=('nat', 'first'), local=('local', 'first'), local_nat=('local_nat', 'first'))


def _or_none(value):
    return value if isinstance(value, str) else None


def index(tagged, finishes, waiting):
    """docs/data/local_players/index.json. finishes = {(season, team): finish of `clubs.season_rows`}; waiting = the
    unfinished season or None."""
    seasons = sorted(int(s) for s in tagged['season'].unique())
    played = tagged.groupby('team')['season'].nunique()
    steady = sorted(t for t, n in played.items() if n >= len(seasons) - 1)
    trend, clubs, born = [], [], {}
    for s in seasons:
        rows = tagged[tagged['season'] == s]
        trend.append({'s': s, 'b': _round(_share(rows)), 'n': _round(_share(rows, 'local_nat', 'nat')),
                      'p': _round(_share(rows, value='pts')),
                      'st': _round(_share(rows[rows['team'].isin(steady)]))})
        clubs += _clubs(rows, s, finishes)
        born[str(s)] = _origins(rows)
    unknown = _players(tagged[tagged['birth'].isna()])
    unknown = unknown.sort_values(['minutes', 'season', 'team', 'player_id'], ascending=[False, True, True, True])
    codes = sorted(set(tagged['birth'].dropna()) | set(tagged['nat'].dropna()))
    return {'seasons': seasons, 'open': waiting, 'steady': steady, 'trend': trend, 'clubs': clubs, 'origins': born,
            'countries': {c: origins.COUNTRIES.get(c, c) for c in codes},
            'unknown': [{'p': r.player_id, 'n': r.name, 't': r.team, 's': int(r.season), 'm': round(float(r.minutes))}
                        for r in unknown.itertuples()]}


def season_file(tagged, season):
    """{season, clubs: {team: [player]}}: each club's players who are local by birth or by nationality, most minutes
    first. `s` = share of all the club's minutes, `l` = local by birth."""
    rows = tagged[tagged['season'] == season]
    total = rows.groupby('team')['minutes'].sum()
    players = _players(rows).sort_values(['minutes', 'player_id'], ascending=[False, True])
    out = {t: [] for t in sorted(total.index)}
    for r in players[players['local'] | players['local_nat']].itertuples():
        out[r.team].append({'p': r.player_id, 'n': r.name, 'm': round(float(r.minutes)), 'pts': int(r.pts),
                            's': _round(float(r.minutes / total[r.team])), 'b': _or_none(r.birth),
                            'c': _or_none(r.nat), 'l': bool(r.local)})
    return {'season': season, 'clubs': out}
