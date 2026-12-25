"""Foul codes of the league's play-by-play, for every module that has to recognise a foul.

The league renames them between seasons: since 2026-27 a technical is CMT1 or CMT2 (before: CMT) and an unsportsmanlike
foul is CMU_FL (flagrant) or CMU_DI (disruptive) (before: CMU). tests/test_play_codes.py fails when the current season
has a code nobody knows yet.
"""

# Fighting and bench fighting (16 rows in all seasons): in 2022-23 each stands beside the ejection it repeats.
FIGHTING = frozenset({'F', 'BF'})
# Fouls committed. Not here: 'OF' (an offensive foul, which ends a possession) and 'RV' (a foul drawn).
FOULS = frozenset({
    'CM',                                   # personal
    'CMT', 'CMT1', 'CMT2',                  # technical
    'CMU', 'CMU_FL', 'CMU_DI',              # unsportsmanlike: flagrant, disruptive
    'CMD', 'CMTI',                          # disqualifying, throw-in
    'C', 'B',                               # coach, bench
}) | FIGHTING
