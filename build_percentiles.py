"""Write docs/data/percentiles/{season}.json: per-season player percentile rankings."""
import glob
import json
import os

import pandas as pd

import percentiles as P
from build_player_pages import _dump, _write_if_changed
from player_games import DTYPES, of_seasons
from fetch_player_career_stats import since_first_season
from player_pages import find_aliases
from season_config import ALL_SEASONS, COMPLETED_SEASONS, CURRENT_SEASON, season_label


def _load_json(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def main(csv_glob='data_cache/player_games_*.csv', career_path='docs/data/current/player_career_stats.json',
         dashboard_path='docs/data/current/dashboard.json', out_dir='docs/data/percentiles'):
    paths = of_seasons(sorted(glob.glob(csv_glob)), ALL_SEASONS)
    report = {'written': 0, 'unchanged': 0, 'unmatched_impact': [], 'impact': False}
    if not paths:
        print('No player_games CSVs found; nothing to do.')
        return report
    games = pd.concat([pd.read_csv(p, dtype=DTYPES) for p in paths], ignore_index=True)
    games['player_id'] = games['player_id'].astype(str).str.strip()

    career = (_load_json(career_path) or {}).get('players', {})
    latest = games.sort_values(['date', 'gamecode'], kind='stable').groupby('player_id')['player_name'].last()
    aliases = find_aliases(latest.to_dict(), since_first_season(career))   # not the retired names
    games['player_id'] = games['player_id'].map(lambda c: aliases.get(c, c))

    totals = P.season_totals(games)
    seasons = sorted(set(totals.index.get_level_values('season')))
    completed = [s for s in COMPLETED_SEASONS if s in seasons]
    pool = P.all_pool(totals, completed)
    all_n = sum(int(P.qualified(totals.xs(s, level='season'))['games'].sum()) for s in completed)
    all_range = (f"{season_label(min(completed))} to {season_label(max(completed))}" if completed else '')
    pool_info = {'all': all_n, 'all_range': all_range}

    dashboard = _load_json(dashboard_path)
    use_dash = bool(dashboard) and dashboard.get('season') == CURRENT_SEASON
    for season in seasons:
        t = totals.xs(season, level='season')
        impact = positions = None
        if season == CURRENT_SEASON and use_dash:
            impact, unmatched = P.match_impact(dashboard, t['name'].to_dict())
            positions = {r['code']: r['position'] for r in dashboard.get('player_stats') or []
                         if r.get('code') and r.get('position')}
            report['unmatched_impact'] = unmatched
            report['impact'] = True
        payload = P.season_payload(season, t, pool, pool_info, season != CURRENT_SEASON, impact, positions)
        if _write_if_changed(os.path.join(out_dir, f'{season}.json'), _dump(payload)):
            report['written'] += 1
        else:
            report['unchanged'] += 1
    print(f"Percentiles: {report['written']} written, {report['unchanged']} unchanged, "
          f"impact={report['impact']}, unmatched impact names: {len(report['unmatched_impact'])}")
    for n in report['unmatched_impact']:
        print(f'  unmatched: {n}')
    return report


if __name__ == '__main__':
    main()
