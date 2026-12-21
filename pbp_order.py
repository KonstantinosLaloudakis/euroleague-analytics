"""Play-by-play row order: file order is play order; NUMBEROFPLAY is only an identifier.

The league corrects play-by-play after games. A corrected play gets a new, high NUMBEROFPLAY
but stays at its real place in the feed, so the API's row order (kept by our caches: each game's
rows are contiguous, and a refetched game's rows are re-appended as one block in the API's
order) is the order the plays happened. Sorting by NUMBEROFPLAY moves those corrections later,
sometimes into a later period (17-157 rows per season walk back a period in NUMBEROFPLAY
order, none in file order). So every consumer walks a game's rows in file order and never
sorts by NUMBEROFPLAY (tests/test_play_order.py enforces this for pipeline modules).
"""
GAME_KEYS = ('Season', 'Gamecode')


def in_play_order(df, by_game=False):
    """`df` with its rows in play (file) order.

    A frame from read_csv carries a RangeIndex in file order, and filters, groupby slices and
    copies keep it, so a stable sort on a unique index restores file order after any reordering.
    A non-unique index (e.g. pd.concat without ignore_index) says nothing about file order, so the
    current row order is kept. `by_game` then groups the rows by game (Season and Gamecode, when
    present) with a stable sort, so each game's rows keep their own order.
    """
    out = df
    if not out.index.is_monotonic_increasing and out.index.is_unique:
        out = out.sort_index(kind='stable')
    if by_game:
        keys = [k for k in GAME_KEYS if k in out.columns]
        if keys:
            out = out.sort_values(keys, kind='stable')
    return out
