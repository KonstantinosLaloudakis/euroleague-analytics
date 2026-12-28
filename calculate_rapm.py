"""Current-season informed RAPM, written to rapm_ratings{EUROLEAGUE_ROUND_SUFFIX}.json.

Thin wrapper over the impact pipeline: stints come from docs/data/onoff/{S}.json (build_onoff.py), box scores
from data_cache/player_games_{S}.csv, and the method lives in impact.py. Players are keyed by career code.
"""
import json
import os
import sys

import impact
from build_impact import CACHE_DIR, ONOFF_DIR, OUT_DIR, load_season, player_meta, stored_constants
from round_files import ROUNDS_DIR
from season_config import CURRENT_SEASON

MIN_MINUTES = 100


def rapm_rows(df, box, min_minutes=MIN_MINUTES):
    """Dashboard rows from an impact.fit_rapm frame; players under `min_minutes` official minutes are dropped."""
    meta = player_meta(box, box.attrs.get('onoff_names'))
    rows = []
    for r in df.itertuples(index=False):
        m = meta.get(r.code)
        if m is None or m['min'] < min_minutes:
            continue
        rows.append({
            'code': r.code,
            'player': m['name'],
            'team': m['team'] or 'UNK',
            'RAPM': round(float(r.rapm), 2),
            'ORAPM': round(float(r.orapm), 2),
            'DRAPM': round(float(r.drapm), 2),
            'RAPM_basic': round(float(r.rapm_basic), 2),
            'prior': round(float(r.prior), 2),
            'est_minutes': round(m['min'], 0),
            'possessions': round(float(r.poss), 0),
        })
    rows.sort(key=lambda x: (-x['RAPM'], x['code']))
    for i, row in enumerate(rows):
        row['RAPM_Rank'] = i + 1
    return rows


def main(onoff_dir=ONOFF_DIR, cache_dir=CACHE_DIR, out_dir=ROUNDS_DIR, impact_dir=OUT_DIR):
    data = load_season(CURRENT_SEASON, onoff_dir, cache_dir)
    if data is None:
        print(f'{CURRENT_SEASON}: on/off or player_games missing, skipping RAPM')
        return 0
    stints, box = data
    if not stints:
        print(f'{CURRENT_SEASON}: no stints yet, skipping RAPM')
        return 0
    constants = stored_constants(impact_dir)
    box_model = constants['box_model'] if constants else None   # the same weights build_impact.py uses
    df, info = impact.fit_rapm(stints, box, box_model)
    rows = rapm_rows(df, box)
    suffix = os.environ.get('EUROLEAGUE_ROUND_SUFFIX', '')
    os.makedirs(out_dir, exist_ok=True)
    outfile = os.path.join(out_dir, f'rapm_ratings{suffix}.json')
    with open(outfile, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=4, ensure_ascii=False)
    print(f"{info['n_stints']} stints, {info['n_players']} players, "
          f"{'stored box weights' if box_model else 'no box weights (run build_impact.py)'}; "
          f'saved {len(rows)} player ratings to {outfile}')
    for r in rows[:10]:
        print(f"  {r['RAPM_Rank']:<3} {r['player']:<28} {r['team']:<4} {r['RAPM']:>+6.2f} "
              f"(O {r['ORAPM']:>+5.2f} / D {r['DRAPM']:>+5.2f})")
    return 0


if __name__ == '__main__':
    sys.exit(main())
