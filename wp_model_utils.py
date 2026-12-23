"""In-game win probability: one formula, used by Replay, WPA, Big Moments, Game Control and garbage time.

The home margin at the end of the game is taken as normal around the current margin plus what the home side is still
expected to gain, with less uncertainty as time runs out:

    t = seconds left / 2400      (in overtime: seconds left in that overtime)
    P(home wins) = Phi( (margin + t * edge) / (sd * sqrt(t + c)) )

`edge` is the margin the home side is expected to win by before tip-off: home court (none in the Final Four) plus the
two teams' strength gap going into the game (team_strength.py). The coefficients live in wp_model_coefs.json, fitted by
fit_wp_model.py on completed seasons.
"""
import json
import os

import numpy as np
from scipy.special import ndtr

ROOT = os.path.dirname(os.path.abspath(__file__))
COEFS_PATH = os.path.join(ROOT, 'wp_model_coefs.json')
STRENGTH_PATH = os.path.join(ROOT, 'data_cache', 'team_strength.json')

REGULATION = 2400
PERIOD, OVERTIME = 600, 300

_coefs = None
_strengths = None
_warned = set()


# ── game clock ────────────────────────────────────────────────

def period_length(period):
    return PERIOD if period <= 4 else OVERTIME


def seconds_left(period, period_secs):
    """Seconds the formula works with: to the end of regulation, or to the end of the overtime being played."""
    return period_secs + (4 - period) * PERIOD if period <= 4 else period_secs


def seconds_elapsed(period, period_secs):
    """Seconds since tip-off; overtimes follow the 40 minutes, five minutes each."""
    if period <= 4:
        return period * PERIOD - period_secs
    return REGULATION + (period - 4) * OVERTIME - period_secs


# ── the formula ───────────────────────────────────────────────

def load_coefs():
    """home and strength (points; strength per 10 rating points), sd and c."""
    global _coefs
    if _coefs is None:
        with open(COEFS_PATH, encoding='utf-8') as f:
            _coefs = json.load(f)
    return _coefs


def pregame_edge(strength=0.0, neutral=False, coefs=None):
    """Margin the home side is expected to win by, from the rating gap (home minus away)."""
    c = coefs or load_coefs()
    return (0.0 if neutral else c['home']) + c['strength'] * strength / 10


def predict_wp_batch(margin, secs, edge=None, coefs=None):
    """Home win probability per state (arrays or scalars). `edge` None = equal teams, home court.

    With no time left the leader has won; a tie counts as one half."""
    c = coefs or load_coefs()
    margin, secs = np.asarray(margin, dtype=float), np.asarray(secs, dtype=float)
    edge = c['home'] if edge is None else np.asarray(edge, dtype=float)
    t = np.maximum(secs, 0) / REGULATION
    live = ndtr((margin + t * edge) / (c['sd'] * np.sqrt(t + c['c'])))
    return np.where(secs > 0, live, np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, 0.5)))


def predict_wp(margin, secs, edge=None):
    """Home win probability for one state."""
    return float(predict_wp_batch(margin, secs, edge))


# ── the edge of a real game ───────────────────────────────────

def _load_strengths():
    global _strengths
    if _strengths is None:
        try:
            with open(STRENGTH_PATH, encoding='utf-8') as f:
                _strengths = json.load(f)
        except FileNotFoundError:
            _strengths = {}
    return _strengths


def game_edge(season, gamecode):
    """Pre-game edge of the home side. A game without a rating counts as equal teams, with a warning per season:
    it means team_strength.py has not run since the game was fetched."""
    entry = _load_strengths().get(str(season), {}).get(str(int(gamecode)))
    if entry is None:
        if season not in _warned:
            _warned.add(season)
            print(f'[WP] No team strength for game {gamecode} of {season}: equal teams used (run team_strength.py).')
        return pregame_edge()
    return pregame_edge(entry[0], neutral=bool(entry[1]))
