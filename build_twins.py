"""Build Historical Twins: for every eligible player-season, the 5 most similar seasons by other players.

Reads the official box scores (``data_cache/player_games_*.csv``), writes one compact JSON per player
plus ``index.json`` to ``docs/data/twins/``. Helpers live in ``twins.py``. Candidates are completed
seasons only; queries are every eligible season. Files are rewritten only when their bytes change.
"""
import glob
import json
import os

import pandas as pd

import player_games
import twins
from fetch_player_career_stats import OUT_FULL
from season_config import ALL_SEASONS, COMPLETED_SEASONS

OUT_DIR = os.path.join('docs', 'data', 'twins')


def _dump(obj):
    return json.dumps(obj, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def _line(row):
    return {'ppg': round(float(row['ppg']), 1), 'rpg': round(float(row['rpg']), 1),
            'apg': round(float(row['apg']), 1)}


def _career_names(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as fh:
        players = json.load(fh).get('players', {})
    return {code: p['name'] for code, p in players.items() if p.get('name')}


def _write_if_changed(path, payload):
    if os.path.exists(path):
        with open(path, 'rb') as fh:
            if fh.read() == payload:
                return False
    with open(path, 'wb') as fh:
        fh.write(payload)
    return True


def build(csv_glob='data_cache/player_games_*.csv', career_path=OUT_FULL, out_dir=OUT_DIR,
          completed=COMPLETED_SEASONS):
    files = player_games.of_seasons(sorted(glob.glob(csv_glob)), ALL_SEASONS)
    frames = [pd.read_csv(p, dtype=player_games.DTYPES) for p in files]
    games = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=player_games.COLUMNS)
    profiles = twins.season_profiles(games)
    if profiles.empty:
        raise SystemExit('build_twins: no eligible seasons found; refusing to prune docs/data/twins')
    os.makedirs(out_dir, exist_ok=True)

    Z = twins.zscores(profiles)
    mask = profiles['season'].isin(list(completed)).to_numpy()
    D = twins.pair_scale(Z, mask)
    found = twins.find_twins(profiles, Z, mask, D)

    career = _career_names(career_path)
    rows = profiles.set_index(['player_id', 'season'], drop=False)
    per_player = {}
    for (code, season), picks in found.items():
        row = rows.loc[(code, season)]
        entries = []
        for t in picks:
            src = rows.loc[(t['code'], t['season'])]
            entries.append({'code': t['code'], 'name': career.get(t['code'], str(src['name'])),
                            'season': t['season'], 'team': t['team'], 'score': int(t['score']),
                            'line': _line(src)})
        per_player.setdefault(code, {})[str(season)] = {
            'team': str(row['team']), 'gp': int(row['gp']), 'mpg': round(float(row['mpg']), 1),
            'line': _line(row), 'twins': entries}

    written = unchanged = 0
    for code, seasons in per_player.items():
        payload = _dump({'code': code, 'seasons': dict(sorted(seasons.items()))})
        if _write_if_changed(os.path.join(out_dir, f'{code}.json'), payload):
            written += 1
        else:
            unchanged += 1

    seasons_all = sorted(int(s) for s in profiles['season'].unique())
    index = {'min_gp': twins.MIN_GP, 'min_mpg': twins.MIN_MPG, 'priors': twins.PRIORS,
             'features': twins.FEATURES, 'top': twins.TOP, 'scale_d': round(D, 2),
             'seasons': seasons_all,
             'candidate_seasons': [s for s in seasons_all if s in set(completed)]}
    if _write_if_changed(os.path.join(out_dir, 'index.json'), _dump(index)):
        written += 1
    else:
        unchanged += 1

    removed = 0
    for path in glob.glob(os.path.join(out_dir, '*.json')):
        base = os.path.basename(path)
        if base != 'index.json' and base[:-5] not in per_player:
            os.remove(path)
            removed += 1
    return {'players': len(per_player), 'written': written, 'unchanged': unchanged,
            'removed': removed, 'seasons': seasons_all}


if __name__ == '__main__':
    r = build()
    print(f"Historical twins: {r['players']} players, {r['written']} written, {r['unchanged']} unchanged, "
          f"{r['removed']} removed, seasons {r['seasons'][:1]}..{r['seasons'][-1:]}")
