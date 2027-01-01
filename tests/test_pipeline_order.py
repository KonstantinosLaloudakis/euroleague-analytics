"""refresh_all.py must run each compute step after the steps whose outputs it reads."""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), '..')


def _step_order():
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    return re.findall(r"['\"]([a-z_0-9]+\.py)['\"]", src)


def test_wpa_runs_before_mvp_scores():
    # calculate_mvp_scores.py reads this round's wpa_ratings_R{N}.json (25% of the
    # score). If WPA runs later, the first run of every round scores WPA as 0.
    order = _step_order()
    assert order.index('calculate_wpa.py') < order.index('calculate_mvp_scores.py')


def test_team_strength_runs_before_everything_that_reads_it():
    order = _step_order()
    assert order.index('fetch_player_games.py') < order.index('team_strength.py')
    for step in ('calculate_wpa.py', 'calculate_elo.py', 'build_big_moments.py', 'calculate_gci.py'):
        assert order.index('team_strength.py') < order.index(step)


def test_both_workflows_keep_team_strength_current():
    # it once stopped for nine months, and every game counted as two equal teams
    flows = os.path.join(ROOT, '.github', 'workflows')
    replay = open(os.path.join(flows, 'wp_replay_update.yml'), encoding='utf-8').read()
    assert replay.index('fetch_all_seasons.py') < replay.index('team_strength.py') < replay.index('preprocess_wp_data.py')
    refresh = open(os.path.join(flows, 'refresh_data.yml'), encoding='utf-8').read()
    assert 'data_cache/team_strength.json' in next(x for x in refresh.splitlines() if 'git add docs/data/' in x)
    assert 'data_cache/team_totals_*.json' in next(x for x in refresh.splitlines() if 'git add docs/data/' in x)


def test_player_games_fetched_after_schedule():
    order = _step_order()
    assert order.index('fetch_schedule.py') < order.index('fetch_player_games.py')


def test_coach_pages_run_after_their_inputs():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_coaches.py', 'build_timeouts.py'):
        assert order.index(step) < order.index('build_coaches.py')
    assert order.index('fetch_player_games.py') < order.index('fetch_coaches.py')


def test_playoff_series_run_after_the_box_scores_and_coach_pages():
    order = _step_order()
    assert order.index('fetch_player_games.py') < order.index('build_coaches.py') < order.index('build_series.py')


def test_projections_run_after_the_box_scores_birth_dates_and_impact():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_birth_dates.py', 'build_impact.py', 'build_greatest_teams.py'):
        assert order.index(step) < order.index('build_projections.py')


def test_transfers_are_built_right_after_the_projections():
    order = _step_order()
    assert order.index('fetch_transfers.py') < order.index('build_transfers.py')
    assert order.index('build_transfers.py') == order.index('build_projections.py') + 1


def test_transfer_sources_are_fetched_after_the_box_scores():
    order = _step_order()
    assert order.index('fetch_player_games.py') < order.index('fetch_birth_dates.py') < order.index('fetch_transfers.py')


def test_refresh_workflow_commits_the_coach_caches():
    src = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    add = next(line for line in src.splitlines() if 'git add docs/data/' in line)
    assert 'data_cache/coaches_*.json' in add and 'data_cache/coach_people.json' in add
    assert 'data_cache/birth_dates.json' in add
    assert 'data_cache/origins.json' in add
    assert 'data_cache/transfers/*.json' in add


def test_aging_runs_right_after_league_history_and_after_what_it_reads():
    order = _step_order()
    for step in ('fetch_birth_dates.py', 'build_impact.py'):
        assert order.index(step) < order.index('build_aging.py')
    assert order.index('build_aging.py') == order.index('build_league_history.py') + 1


def test_home_court_runs_right_after_aging_and_after_what_it_reads():
    order = _step_order()
    for step in ('fetch_game_info.py', 'build_aging.py'):
        assert order.index(step) < order.index('build_home_court.py')
    assert order.index('build_home_court.py') == order.index('build_aging.py') + 1


def test_commit_flag_stages_the_history_pages():
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    staged = re.findall(r"'docs/data/([a-z_]+)'", src[src.index('PHASE 5: GIT AUTOMATION'):])
    assert {'assists', 'awards', 'team_fouls', 'fouls_drawn', 'clubs', 'coaches', 'local_players', 'season_pages', 'series', 'starts', 'timeouts', 'transfers', 'twins'} <= set(staged)
    assert "'docs/data/aging.json'" in src[src.index('PHASE 5: GIT AUTOMATION'):]
    assert "'docs/data/home_court.json'" in src[src.index('PHASE 5: GIT AUTOMATION'):]


def test_impact_ratings_run_before_rapm():
    # build_impact.py stores the box-score weights calculate_rapm.py reads.
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert src.index("'build_impact.py'") < src.index("'calculate_rapm.py'")


def test_club_pages_run_after_everything_they_read():
    order = _step_order()
    for step in ('fetch_standings.py', 'fetch_coaches.py', 'build_impact.py', 'build_series.py'):
        assert order.index(step) < order.index('build_clubs.py')


def test_season_pages_run_after_everything_they_read():
    # the league's pace is written by calculate_game_records.py, the rest is what the club pages read
    order = _step_order()
    for step in ('fetch_standings.py', 'fetch_coaches.py', 'build_impact.py', 'build_series.py', 'build_clubs.py',
                 'calculate_game_records.py'):
        assert order.index(step) < order.index('build_seasons.py')


def test_awards_run_after_everything_they_read():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_coaches.py', 'fetch_birth_dates.py', 'build_impact.py',
                 'build_seasons.py'):
        assert order.index(step) < order.index('build_awards.py')


def test_starts_run_after_the_box_scores_and_club_pages():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_coaches.py', 'build_clubs.py'):
        assert order.index(step) < order.index('build_starts.py')


def test_scouting_runs_after_the_shots_club_pages_and_transfers():
    order = _step_order()
    for step in ('fetch_shot_data.py', 'build_clubs.py', 'build_transfers.py'):
        assert order.index(step) < order.index('build_scouting.py')
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    assert 'data_cache/roles_*.json' in next(x for x in flow.splitlines() if 'git add docs/data/' in x)


def test_local_players_run_after_the_box_scores_countries_and_schedule():
    order = _step_order()
    for step in ('fetch_schedule.py', 'fetch_player_games.py', 'fetch_coaches.py', 'fetch_birth_dates.py'):
        assert order.index(step) < order.index('build_local_players.py')
    assert order.index('build_local_players.py') == order.index('build_starts.py') + 1


def test_possession_starts_are_built_right_after_the_timeouts():
    # the shot values need build_shot_quality.py's rates, which runs before the Timeouts page
    order = _step_order()
    assert order.index('build_shot_quality.py') < order.index('build_timeouts.py')
    assert order.index('build_possession_starts.py') == order.index('build_timeouts.py') + 1


def test_assists_are_built_right_after_fouls_drawn():
    # they need the shot values' rates and the fetched shot files
    order = _step_order()
    for step in ('fetch_shot_data.py', 'build_shot_quality.py'):
        assert order.index(step) < order.index('build_assists.py')
    assert order.index('build_assists.py') == order.index('build_fouls_drawn.py') + 1


def test_team_fouls_are_built_right_after_the_possession_starts():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_coaches.py'):
        assert order.index(step) < order.index('build_team_fouls.py')
    assert order.index('build_team_fouls.py') == order.index('build_possession_starts.py') + 1


def test_fouls_drawn_is_built_right_after_team_fouls():
    order = _step_order()
    for step in ('fetch_player_games.py', 'fetch_pbp.py'):
        assert order.index(step) < order.index('build_fouls_drawn.py')
    assert order.index('build_fouls_drawn.py') == order.index('build_team_fouls.py') + 1


def test_the_scoring_clock_is_built_right_after_the_assists():
    # it reads the rotation files of the same run
    order = _step_order()
    assert order.index('build_rotations.py') < order.index('build_scoring_clock.py')
    assert order.index('build_scoring_clock.py') == order.index('build_assists.py') + 1
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert 'docs/data/scoring_clock.json' in src[src.index('PHASE 5: GIT AUTOMATION'):]


def test_teammate_shots_are_built_right_after_the_scoring_clock():
    # the current season's lineups and the stored shot values come first
    order = _step_order()
    for step in ('build_lineups.py', 'build_shot_quality.py'):
        assert order.index(step) < order.index('build_teammate_shots.py')
    assert order.index('build_teammate_shots.py') == order.index('build_scoring_clock.py') + 1
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert 'docs/data/teammate_shots.json' in src[src.index('PHASE 5: GIT AUTOMATION'):]
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    assert 'data_cache/teammate_shots_*.json' in next(x for x in flow.splitlines() if 'git add docs/data/' in x)


def test_coaching_decisions_are_built_right_after_the_coach_pages():
    # they read this run's rotations, team strength and coach cache
    order = _step_order()
    for step in ('fetch_coaches.py', 'team_strength.py', 'build_rotations.py'):
        assert order.index(step) < order.index('build_coach_decisions.py')
    assert order.index('build_coach_decisions.py') == order.index('build_coaches.py') + 1
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert 'docs/data/coach_decisions.json' in src[src.index('PHASE 5: GIT AUTOMATION'):]
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    assert 'data_cache/coach_decisions_*.json' in next(x for x in flow.splitlines() if 'git add docs/data/' in x)


def test_next_round_is_built_right_after_the_dashboard_export():
    # it reads this run's forecast with dates, and shows the chances the export publishes
    order = _step_order()
    assert order.index('build_next_round.py') == order.index('export_dashboard_data.py') + 1
    assert order.index('simulate_monte_carlo.py') < order.index('export_dashboard_data.py')


def test_the_league_history_is_built_after_pace_and_the_box_scores_and_committed():
    order = _step_order()
    for step in ('fetch_player_games.py', 'calculate_game_records.py'):
        assert order.index(step) < order.index('build_league_history.py')
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert "'docs/data/league_history.json'" in src[src.index('PHASE 5: GIT AUTOMATION'):]


def test_game_highs_are_built_right_after_the_game_records():
    # the box scores come first; in the compute phase, so that --no-fetch builds the lists too
    order = _step_order()
    assert order.index('fetch_player_games.py') < order.index('build_game_highs.py')
    assert order.index('build_game_highs.py') == order.index('calculate_game_records.py') + 1


def test_game_info_is_fetched_right_after_the_box_scores_and_committed():
    order = _step_order()
    assert order.index('fetch_game_info.py') == order.index('fetch_player_games.py') + 1
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert 'data_cache/game_info_*.csv' in src[src.index('PHASE 5: GIT AUTOMATION'):]
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    assert 'data_cache/game_info_*.csv' in next(x for x in flow.splitlines() if 'git add docs/data/' in x)


def test_team_highs_are_built_after_the_finder_files():
    order = _step_order()
    assert order.index('build_player_pages.py') < order.index('build_team_highs.py')
    assert order.index('build_team_highs.py') == order.index('build_game_highs.py') + 1


def test_preview_pictures_are_drawn_after_the_stories_data_and_cannot_hold_it_back():
    # a picture that cannot be drawn must not stop the commit of the data
    order = _step_order()
    for step in ('build_league_history.py', 'build_aging.py', 'build_home_court.py', 'build_team_fouls.py',
                 'build_fouls_drawn.py'):
        assert order.index(step) < order.index('make_previews.py')
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert src.index('n_core = len(results)') < src.index("'make_previews.py'")


def test_preview_pictures_are_committed():
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    staged = src[src.index('PHASE 5: GIT AUTOMATION'):]
    assert "'docs/previews'" in staged and "'docs/og-image.png'" in staged
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    add = next(x for x in flow.splitlines() if 'git add docs/data/' in x)
    assert ' docs/previews/ ' in add and ' docs/og-image.png ' in add


def test_eurocup_is_fetched_before_the_player_pages_and_committed():
    order = _step_order()
    assert order.index('fetch_eurocup.py') == order.index('fetch_game_info.py') + 1
    assert order.index('fetch_eurocup.py') < order.index('build_player_pages.py')
    src = open(os.path.join(ROOT, 'refresh_all.py'), encoding='utf-8').read()
    assert 'data_cache/eurocup/' in src[src.index('PHASE 5: GIT AUTOMATION'):]
    flow = open(os.path.join(ROOT, '.github', 'workflows', 'refresh_data.yml'), encoding='utf-8').read()
    assert ' data_cache/eurocup/ ' in next(x for x in flow.splitlines() if 'git add docs/data/' in x)
    # the path list of a cache step is part of the cache's identity
    paths = re.findall(r'^ +path: \|\n((?: {10}.*\n)+)', flow, re.M)
    assert len(paths) == 2 and not any('eurocup' in p for p in paths)
