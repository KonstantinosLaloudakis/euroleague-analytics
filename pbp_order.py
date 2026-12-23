"""Play-by-play row order: file order is play order; NUMBEROFPLAY is only an identifier.

The league corrects play-by-play after games. A corrected play gets a new, high NUMBEROFPLAY
but stays at its real place in the feed, so the API's row order (kept by our caches: each game's
rows are contiguous, and a refetched game's rows are re-appended as one block in the API's
order) is the order the plays happened. Sorting by NUMBEROFPLAY moves those corrections later,
sometimes into a later period (17-157 rows per season walk back a period in NUMBEROFPLAY
order, none in file order). So every consumer walks a game's rows in file order and never
sorts by NUMBEROFPLAY (tests/test_play_order.py enforces this for pipeline modules).

The feed calls every overtime period 5. `in_play_order` also numbers them 5, 6, 7... so that a
second overtime (20 games since 2007-08) does not run on the first one's clock.
"""
import numpy as np
import pandas as pd

GAME_KEYS = ('Season', 'Gamecode')


def number_overtimes(df):
    """`df` with PERIOD 5 for the first overtime, 6 for the second and so on.

    MINUTE keeps counting through the overtimes (41-45, 46-50, ...) while the clock restarts, so the two together
    say which one a row belongs to; a row without a clock is a period start (BP) or end. A few regulation games carry
    the end rows of an overtime nobody played: without a score in it, those belong to period 4. Safe to apply twice."""
    if not {'PERIOD', 'MINUTE', 'MARKERTIME', 'PLAYTYPE'} <= set(df.columns):
        return df
    late = ((pd.to_numeric(df['PERIOD'], errors='coerce') >= 5) & pd.to_numeric(df['MINUTE'], errors='coerce').notna()).to_numpy()
    if not late.any():
        return df
    o = df[late]
    clock = o['MARKERTIME'].astype(str).str.extract(r'(-?\d+):(-?\d+)').astype(float)
    left = clock[0] * 60 + clock[1]
    left = left.fillna(pd.Series(np.where(o['PLAYTYPE'].astype(str).str.strip() == 'BP', 300, 0), index=left.index))
    minute = pd.to_numeric(o['MINUTE'], errors='coerce')
    nth = np.floor((minute - 41 - (300 - left) / 60) / 5 + 0.5).clip(lower=0).astype(int)
    out = df.copy()
    period = out['PERIOD'].to_numpy(copy=True)
    period[late] = 5 + nth.to_numpy()
    if 'POINTS_A' in df.columns:
        game = o['Gamecode'] if 'Gamecode' in o else pd.Series(0, index=o.index)
        played = o['POINTS_A'].notna().groupby(game).transform('any').to_numpy()
        ends = o['PLAYTYPE'].astype(str).str.strip().isin(['EP', 'EG']).to_numpy()
        period[np.flatnonzero(late)[ends & ~played]] = 4
    out['PERIOD'] = period
    return out


def in_play_order(df, by_game=False):
    """`df` with its rows in play (file) order and its overtimes numbered (`number_overtimes`).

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
    return number_overtimes(out)
