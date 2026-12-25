"""Rules of the Scouting Report page: which baskets came from a teammate's pass.

A basket is assisted when an AS of the same team follows it within ASSIST_ROWS rows of the same game, before another
basket. Where none does, an AS on the row just before it counts, when it is of the same team, by another player and not
already counted (the feed often wrote the assist first until 2015-16). Each assist counts once. Rows are taken in file
order (see pbp_order.py). An assist of free throws normally has no basket and counts for no one; an assist the feed puts
elsewhere is missed, so the share is slightly low.
"""
BASKETS = frozenset({'2FGM', '3FGM', 'LAYUPMD', 'DUNK'})
ASSIST_ROWS = 3


def _text(column):
    return column.fillna('').astype(str).str.strip().to_numpy()


def assisted(pbp):
    """{player code: [assisted baskets, baskets]} from one season's play-by-play (Gamecode, CODETEAM, PLAYER_ID,
    PLAYTYPE) in file order; codes without the leading P."""
    game = pbp['Gamecode'].to_numpy()
    team, player, kind = (_text(pbp[c]) for c in ('CODETEAM', 'PLAYER_ID', 'PLAYTYPE'))

    def is_assist(j, i):
        return kind[j] == 'AS' and game[j] == game[i] and team[j] == team[i]

    out, used, open_baskets = {}, set(), []
    for i, play in enumerate(kind):
        code = player[i].removeprefix('P')
        if play not in BASKETS or not code:
            continue
        row = out.setdefault(code, [0, 0])
        row[1] += 1
        after = None
        for j in range(i + 1, min(i + 1 + ASSIST_ROWS, len(kind))):
            if game[j] != game[i] or kind[j] in BASKETS:
                break
            if is_assist(j, i):
                after = j
                break
        if after is None:
            open_baskets.append((i, row))
        else:
            used.add(after)
            row[0] += 1
    # only now is it known which assists the baskets before them have taken
    for i, row in open_baskets:
        if i and is_assist(i - 1, i) and player[i - 1] != player[i] and i - 1 not in used:
            row[0] += 1
    return out
