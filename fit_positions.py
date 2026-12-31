"""Fit how a player's position follows from the box scores (position_model.json), for the seasons without listed positions.

The listed positions (Guard, Forward, Center) are those of the current season's dashboard; a logistic regression on the
style of play (`foul_targets.STYLE`). `agree` = % right on players left out of the fit (10 parts), `swapped` = % of
guards called centers or the reverse. Run by hand. A refit is optional; it needs a season in which most
players have 100 minutes, and `build_team_fouls.py --all` after it:

    python fit_positions.py
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import foul_targets as T
from player_games import DTYPES
from season_config import CURRENT_SEASON

MIN_MINUTES = 100


def main(cache_dir='data_cache', dashboard='docs/data/current/dashboard.json', out=T.MODEL_PATH):
    with open(dashboard, encoding='utf-8') as f:
        data = json.load(f)
    if data.get('season') != CURRENT_SEASON:
        raise SystemExit(f'{dashboard} is not of {CURRENT_SEASON}')
    listed = {r['code']: r['position'] for r in data['player_stats'] if r.get('position') in T.POSITIONS}
    box = pd.read_csv(os.path.join(cache_dir, f'player_games_{CURRENT_SEASON}.csv'), dtype=DTYPES)
    x = T.style(box)
    minutes = box.assign(player_id=box['player_id'].astype(str).str.strip()).groupby('player_id')['minutes'].sum()
    x = x[x.index.isin(listed) & (minutes.reindex(x.index) >= MIN_MINUTES)]
    y = np.array([listed[c] for c in x.index])
    model = make_pipeline(StandardScaler(), LogisticRegression(C=.5, max_iter=2000))
    held_out = cross_val_predict(model, x.to_numpy(), y, cv=10)
    swapped = [{a, b} == {'Guard', 'Center'} for a, b in zip(held_out, y)]
    model.fit(x.to_numpy(), y)
    scale, fit = model[0], model[1]
    found = {'season': CURRENT_SEASON, 'n': len(y), 'agree': round(100 * float((held_out == y).mean()), 1),
             'swapped': round(100 * float(np.mean(swapped)), 1), 'style': list(T.STYLE), 'classes': list(fit.classes_),
             'mean': [round(float(v), 5) for v in scale.mean_], 'sd': [round(float(v), 5) for v in scale.scale_],
             'coef': [[round(float(v), 5) for v in row] for row in fit.coef_],
             'intercept': [round(float(v), 5) for v in fit.intercept_]}
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(found, f, indent=1)
        f.write('\n')
    print(f"{len(y)} players, {found['agree']}% right when left out, {found['swapped']}% guard for center or the reverse")


if __name__ == '__main__':
    main()
