"""Play-by-play is walked in file order: pipeline modules never order rows by NUMBEROFPLAY.

See pbp_order.py: the league's corrections carry a new, high NUMBEROFPLAY at their real place in
the feed, so NUMBEROFPLAY is an identifier, never a sort key.
"""
import ast
import os
import re

import pandas as pd

from pbp_order import in_play_order

ROOT = os.path.join(os.path.dirname(__file__), '..')
SEEDS = {'refresh_all', 'fetch_all_seasons', 'preprocess_wp_data', 'calculate_game_records',
         'build_lineups', 'rebuild_mvp_race', 'fit_oracle_model', 'wp_replay'}
ARG_ORDER = {'sort_values', 'sort', 'sorted', 'argsort', 'sort_index', 'merge_asof', 'nsmallest', 'nlargest',
             'min', 'max'}      # ordered by what is passed in
RECV_ORDER = {'sort_values', 'argsort', 'idxmin', 'idxmax', 'rank', 'min', 'max', 'nsmallest', 'nlargest'}  # by the receiver
ORDER_OPS = (ast.Lt, ast.LtE, ast.Gt, ast.GtE)
NOP = re.compile(r'NUMBEROFPLAY')


def _modules():
    return {f[:-3] for f in os.listdir(ROOT) if f.endswith('.py')}


def _source(mod):
    return open(os.path.join(ROOT, mod + '.py'), encoding='utf-8').read()


def pipeline_modules():
    """Every module the pipeline runs or imports: scripts named in refresh_all.py and the
    workflows' entry points, plus their local imports and the scripts they name, transitively."""
    mods = _modules()
    seeds = set(SEEDS) | set(re.findall(r"['\"]([A-Za-z0-9_]+)\.py['\"]", _source('refresh_all')))
    seen, stack = set(), [m for m in seeds if m in mods]
    while stack:
        m = stack.pop()
        if m in seen:
            continue
        seen.add(m)
        src = _source(m)
        for node in ast.walk(ast.parse(src)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split('.')[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module.split('.')[0]]
            stack += [n for n in names if n in mods and n not in seen]
        stack += [s for s in re.findall(r"['\"]([A-Za-z0-9_]+)\.py['\"]", src) if s in mods and s not in seen]
    return sorted(seen)


FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _scope_nodes(scope):
    """Nodes of one scope (a module or function body), not descending into nested functions."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, FUNCS):
            stack += list(ast.iter_child_nodes(node))


def _column_names(scope):
    """Names in one scope that hold a NUMBEROFPLAY column name: `key = 'NUMBEROFPLAY'`, or a
    conditional of such strings."""
    names = set()
    for node in _scope_nodes(scope):
        if isinstance(node, ast.Assign):
            v = node.value
            leaves = [v.body, v.orelse] if isinstance(v, ast.IfExp) else [v]
            if all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in leaves) \
                    and any(NOP.search(x.value) for x in leaves):
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return names


def nop_ordering_uses(src):
    """(line, text) of calls that sort, rank or pick a min/max by NUMBEROFPLAY, and of <, <=, >, >=
    comparisons of NUMBEROFPLAY values (also through a variable of the same scope holding the column name)."""
    tree = ast.parse(src)
    hits = []
    for scope in [tree] + [n for n in ast.walk(tree) if isinstance(n, FUNCS)]:
        cols = _column_names(scope)

        def names_nop(node):
            return bool(NOP.search(ast.get_source_segment(src, node) or '')) \
                or any(isinstance(n, ast.Name) and n.id in cols for n in ast.walk(node))

        for node in _scope_nodes(scope):
            if isinstance(node, ast.Call):
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
                args = list(node.args) + [k.value for k in node.keywords]
                by_args = name in ARG_ORDER and any(names_nop(a) for a in args)
                by_recv = name in RECV_ORDER and isinstance(f, ast.Attribute) and names_nop(f.value)
                if by_args or by_recv:
                    hits.append((node.lineno, ast.get_source_segment(src, node)))
            elif isinstance(node, ast.Compare) and any(isinstance(op, ORDER_OPS) for op in node.ops):
                if any(names_nop(x) for x in [node.left] + node.comparators):
                    hits.append((node.lineno, ast.get_source_segment(src, node)))
    return sorted(set(hits))


def test_pipeline_never_orders_by_numberofplay():
    offenders = []
    for mod in pipeline_modules():
        for line, text in nop_ordering_uses(_source(mod)):
            offenders.append(f'{mod}.py:{line}: {text}')
    assert not offenders, 'order play-by-play with pbp_order.in_play_order:\n' + '\n'.join(offenders)


def test_scan_covers_the_play_by_play_consumers():
    scanned = set(pipeline_modules())
    for mod in ('timeouts', 'big_moments', 'calculate_wpa', 'lineup_utils', 'lineup_rebuild', 'pbp_games',
                'preprocess_wp_data', 'wp_replay', 'clutchStats', 'export_dashboard_data',
                'possessions', 'garbage_time', 'build_onoff', 'build_rotations', 'calculate_lineups'):
        assert mod in scanned, mod


def test_guard_catches_the_old_patterns():
    for bad in ("df = df.sort_values(['Gamecode', 'NUMBEROFPLAY'])",
                "g = game_df.sort_values('NUMBEROFPLAY', kind='mergesort')",
                "rows.sort(key=lambda r: int(r['NUMBEROFPLAY']))",
                "key = 'NUMBEROFPLAY'\ng = g.sort_values(['PERIOD', key])",
                "key = 'TRUE_NUMBEROFPLAY'\nok = g[key] <= eg.max()",
                "first = g['NUMBEROFPLAY'].idxmin()"):
        assert nop_ordering_uses(bad), bad
    for fine in ("broken_at = int(chrono['NUMBEROFPLAY'].iloc[i])",
                 "cols = ['Gamecode', 'NUMBEROFPLAY', 'PERIOD']",
                 "g = g.drop_duplicates(['NUMBEROFPLAY', 'PLAYTYPE'])"):
        assert not nop_ordering_uses(fine), fine


def test_in_play_order_restores_file_order_and_ignores_numberofplay():
    df = pd.DataFrame({'Gamecode': [1, 1, 1, 2, 2], 'NUMBEROFPLAY': [5, 900, 6, 3, 2]})
    shuffled = df.iloc[[4, 1, 0, 3, 2]]
    assert list(in_play_order(shuffled).index) == [0, 1, 2, 3, 4]
    assert list(in_play_order(df)['NUMBEROFPLAY']) == [5, 900, 6, 3, 2]


def test_in_play_order_by_game_keeps_each_games_rows_in_place():
    df = pd.DataFrame({'Gamecode': [2, 2, 1, 1], 'NUMBEROFPLAY': [9, 1, 7, 3]})
    out = in_play_order(df, by_game=True)
    assert list(out['Gamecode']) == [1, 1, 2, 2]
    assert list(out['NUMBEROFPLAY']) == [7, 3, 9, 1]


def test_in_play_order_keeps_row_order_when_index_is_not_unique():
    df = pd.concat([pd.DataFrame({'Gamecode': [1, 1], 'NUMBEROFPLAY': [2, 1]}),
                    pd.DataFrame({'Gamecode': [2, 2], 'NUMBEROFPLAY': [4, 3]})])
    assert list(in_play_order(df)['NUMBEROFPLAY']) == [2, 1, 4, 3]


def test_overtimes_are_numbered():
    """The feed writes PERIOD 5 for every overtime; MINUTE and the clock say which one it is."""
    rows = [(4, 'EP', None, 41), (5, 'BP', None, 41), (5, '2FGM', '05:00', 41), (5, '2FGM', '00:00', 46), (5, 'EP', None, 46),
            (5, 'BP', None, 46), (5, '2FGM', '04:59', 46), (5, '2FGM', '00:01', 50), (5, 'EP', None, 51),
            (5, 'BP', None, 51), (5, '3FGM', '02:30', 53), (5, 'EG', None, 56)]
    df = pd.DataFrame(rows, columns=['PERIOD', 'PLAYTYPE', 'MARKERTIME', 'MINUTE'])
    once = in_play_order(df)
    assert once.PERIOD.tolist() == [4, 5, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7]
    assert in_play_order(once).PERIOD.tolist() == once.PERIOD.tolist()
    assert df.PERIOD.tolist() == [4] + [5] * 11


def test_column_lists_keep_what_numbers_the_overtimes():
    """Without one of these, number_overtimes leaves every overtime as period 5."""
    import build_big_moments
    import build_shot_quality
    import build_timeouts
    import fit_wp_model
    for mod in (build_big_moments, build_timeouts, fit_wp_model):
        assert {'PERIOD', 'MINUTE', 'MARKERTIME', 'PLAYTYPE'} <= set(mod.PBP_COLUMNS), mod.__name__
    assert {'PERIOD', 'MINUTE', 'MARKERTIME', 'PLAYTYPE'} <= set(build_shot_quality.PBP_COLS)


def test_end_rows_of_an_overtime_nobody_played():
    cols = ['Gamecode', 'PERIOD', 'PLAYTYPE', 'MARKERTIME', 'MINUTE', 'POINTS_A']
    df = pd.DataFrame([(1, 4, '2FGM', '01:00', 40, 67), (1, 5, 'EP', None, 46, None), (1, 5, 'EG', None, 51, None),
                       (2, 5, '2FGM', '01:00', 45, 80), (2, 5, 'EP', None, 46, None)], columns=cols)
    assert in_play_order(df).PERIOD.tolist() == [4, 4, 4, 5, 5]
