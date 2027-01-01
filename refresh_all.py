"""
🏀 EUROLEAGUE ANALYTICS MASTER REFRESH PIPELINE
=================================================
One command to update everything after a new round.

Usage:
    python refresh_all.py                  # Full refresh (fetch + compute + visualize)
    python refresh_all.py --no-fetch       # Skip data fetch (just recompute + visualize)
    python refresh_all.py --viz-only       # Only regenerate visualizations
    python refresh_all.py --commit         # Automatically stage and commit new round files
"""

import subprocess
import sys
import time
import os

from round_files import round_path
from season_config import CURRENT_SEASON, season_label

# Colors for terminal output
GREEN = '\033[92m'
YELLOW = '\033[93m'
RED = '\033[91m'
CYAN = '\033[96m'
BOLD = '\033[1m'
RESET = '\033[0m'

os.environ.setdefault('EUROLEAGUE_SEASON', str(CURRENT_SEASON))  # child scripts agree

PYTHON = os.path.join('.venv', 'Scripts', 'python.exe') if os.name == 'nt' else 'python3'


def run_step(name, script, args=None):
    """Run a script and print status."""
    print(f"\n{CYAN}{'='*60}{RESET}")
    print(f"{BOLD}⏳ {name}...{RESET}")
    print(f"{CYAN}{'='*60}{RESET}")
    
    cmd = [PYTHON, script]
    if args:
        cmd.extend(args)
    
    start = time.time()
    result = subprocess.run(cmd, capture_output=False)
    elapsed = time.time() - start
    
    if result.returncode == 0:
        print(f"{GREEN}✅ {name} completed in {elapsed:.1f}s{RESET}")
        return True
    else:
        print(f"{RED}❌ {name} FAILED (exit code {result.returncode}){RESET}")
        return False


def pipeline_exit_code(results, n_core):
    """Exit code for CI: 0 all passed, 1 a fetch/compute step failed, 2 only later steps failed.

    results[:n_core] are the fetch + compute steps. Their failure means the data
    may be partial or stale, so CI must not commit. A failure after that
    (visualization, export, animation) leaves the data intact: CI commits it and
    still marks the run failed, so a chart bug can't hold back a data update.
    """
    if not all(ok for _, ok in results[:n_core]):
        return 1
    if not all(ok for _, ok in results[n_core:]):
        return 2
    return 0


def main():
    args = sys.argv[1:]
    skip_fetch = '--no-fetch' in args
    viz_only = '--viz-only' in args
    
    print(f"\n{BOLD}{YELLOW}{'='*60}{RESET}")
    print(f"{BOLD}{YELLOW}  🏀 EUROLEAGUE ANALYTICS - FULL REFRESH PIPELINE{RESET}")
    print(f"{BOLD}{YELLOW}{'='*60}{RESET}")
    print(f"Season: {season_label()}")
    
    start_time = time.time()
    results = []

    # ── PHASE 1: DATA FETCH ──
    if not skip_fetch and not viz_only:
        print(f"\n{BOLD}📡 PHASE 1: Fetching Latest Data{RESET}")
        results.append(('Fetch Schedule', run_step(
            'Fetching season schedule (dates + tip-off times)',
            'fetch_schedule.py',
            ['--force']
        )))
        results.append(('Fetch Standings', run_step('Fetching official standings per round', 'fetch_standings.py')))
        results.append(('Fetch Game Stats', run_step(
            'Fetching game stats from EuroLeague API',
            'fetch_mvp_data_v2.py'
        )))
        results.append(('Fetch Play-By-Play', run_step(
            'Fetching play-by-play data from EuroLeague API',
            'fetch_pbp.py',
            ['--force']
        )))
        results.append(('Fetch Shot Data', run_step(
            'Fetching spatial shot data coordinates',
            'fetch_shot_data.py',
            ['--force']
        )))
        results.append(('Fetch Lineups', run_step(
            'Fetching game metadata',
            'fetch_lineups.py'
        )))
        results.append(('Fetch Player Career Stats', run_step(
            'Fetching all-season player career stats from EuroLeague API',
            'fetch_player_career_stats.py',
            ['--force']
        )))
        results.append(('Parse Game Data', run_step(
            'Parsing game results',
            'parse_mvp_data.py'
        )))
        results.append(('Clutch Stats', run_step(
            'Generating clutch stats from play-by-play',
            'generate_clutch_data.py'
        )))
        results.append(('Fetch Player Games', run_step(
            'Fetching per-game player box scores',
            'fetch_player_games.py'
        )))
        results.append(('Fetch Game Info', run_step('Fetching arenas, crowds and quarter scores', 'fetch_game_info.py')))
        results.append(('Fetch EuroCup', run_step('Fetching EuroCup box scores', 'fetch_eurocup.py')))
        # after the box scores: its games are those in the play-by-play or the box scores
        results.append(('Fetch Coaches', run_step('Fetching coach names per game', 'fetch_coaches.py')))
        results.append(('Fetch Birth Dates', run_step('Fetching player birth dates', 'fetch_birth_dates.py')))
        results.append(('Fetch Transfers', run_step('Fetching rosters, bios and transfer lists', 'fetch_transfers.py')))
        results.append(('Build Player Pages', run_step(
            'Building per-player game files and filling career-data gaps',
            'build_player_pages.py'
        )))
    else:
        print(f"\n{YELLOW}⏭️  Skipping data fetch{RESET}")
    
    # ── COMPUTE CURRENT ROUND FOR HISTORY KEEPING ──
    # (placed after fetch+parse so standings reflect the latest data)
    try:
        import json
        with open('mvp_standings_derived.json', 'r') as f:
            standings = json.load(f)
        max_gp = max((t.get('GP', 0) for t in standings.values()), default=0)
        round_suffix = f"_R{max_gp}" if max_gp > 0 else ""
    except Exception as e:
        print(f"{YELLOW}⚠️  Could not determine current round for suffix: {e}{RESET}")
        round_suffix = ""
    
    os.environ['EUROLEAGUE_ROUND_SUFFIX'] = round_suffix
    if round_suffix:
        print(f"{CYAN}📌 Active Round Suffix for Outputs: {round_suffix}{RESET}")
    
    if not viz_only:
        print(f"\n{BOLD}🧮 PHASE 2: Running Compute Engines{RESET}")
        # First: WPA, Big Moments and Game Control read each game's team strength.
        results.append(('Team Strength', run_step(
            'Rating both teams going into every game',
            'team_strength.py'
        )))
        results.append(('Build Lineups', run_step(
            'Rebuilding 5-man lineups from play-by-play substitutions',
            'build_lineups.py'
        )))
        results.append(('Adjusted Ratings', run_step(
            'Computing KenPom Adjusted Ratings + SOS',
            'calculate_adjusted_ratings.py'
        )))
        # WPA before MVP: the MVP score reads this round's wpa_ratings file.
        results.append(('WPA Ratings', run_step(
            'Computing Win Probability Added (WPA)',
            'calculate_wpa.py'
        )))
        results.append(('MVP Scores', run_step(
            'Computing MVP Ladder Scores',
            'calculate_mvp_scores.py'
        )))
        results.append(('TPM Ratings', run_step(
            'Computing True Plus-Minus (TPM)',
            'calculate_tpm.py'
        )))
        results.append(('WIR Ratings', run_step(
            'Computing Weighted Impact Ratings (WIR)',
            'calculate_wir.py'
        )))
        results.append(('Elo Ratings', run_step(
            'Computing Elo Ratings',
            'calculate_elo.py'
        )))
        results.append(('Monte Carlo Sim', run_step(
            'Running Monte Carlo Simulation (10K iterations)',
            'simulate_monte_carlo.py'
        )))
        results.append(('Lineup Net Ratings', run_step(
            'Computing Lineup Net Ratings (5-man + pairs)',
            'calculate_lineups.py'
        )))
        results.append(('On/Off Stints', run_step(
            'Building On/Off stint files',
            'build_onoff.py'
        )))
        results.append(('Rotations', run_step(
            'Building per-game rotation files',
            'build_rotations.py'
        )))
        # Impact first: it stores the box-score weights that RAPM uses.
        results.append(('Impact Ratings', run_step(
            'Computing all-time impact ratings',
            'build_impact.py'
        )))
        results.append(('RAPM Ratings', run_step(
            'Computing Regularized Adjusted Plus-Minus (RAPM)',
            'calculate_rapm.py'
        )))
        results.append(('Shot Quality', run_step(
            'Building shot-location quality (expected points)',
            'build_shot_quality.py'
        )))
        results.append(('Big Moments', run_step(
            'Building Big Moments (scoring WPA, biggest shots)',
            'build_big_moments.py'
        )))
        results.append(('Historical Twins', run_step(
            'Finding historical twins (most similar seasons)',
            'build_twins.py'
        )))
        results.append(('Timeouts', run_step(
            'Building the Timeouts page (runs and timeouts)',
            'build_timeouts.py'
        )))
        results.append(('Possession Starts', run_step(
            'Building How Possessions Start (what each start is worth)',
            'build_possession_starts.py'
        )))
        results.append(('Team Fouls', run_step(
            'Building The Bonus (team fouls and what the bonus is worth)',
            'build_team_fouls.py'
        )))
        results.append(('Fouls Drawn', run_step(
            'Counting who draws fouls',
            'build_fouls_drawn.py'
        )))
        results.append(('Assist Spots', run_step(
            'Building where assists land (the spot of every assisted basket)',
            'build_assists.py'
        )))
        results.append(('Scoring Clock', run_step(
            'Building when players score (by part of the game)',
            'build_scoring_clock.py'
        )))
        results.append(('Teammate Shots', run_step(
            'Building better shots for teammates (On/Off page)',
            'build_teammate_shots.py'
        )))
        results.append(('Coach Pages', run_step(
            'Building the coach pages (records, style, coaching changes)',
            'build_coaches.py'
        )))
        results.append(('Coaching Decisions', run_step(
            'Building the coaching decisions of the Coaches page',
            'build_coach_decisions.py'
        )))
        results.append(('Playoff Series', run_step(
            'Building the playoff series of every season',
            'build_series.py'
        )))
        results.append(('Club Pages', run_step(
            'Building the club pages (story, seasons, records)',
            'build_clubs.py'
        )))
        results.append(('GCI Ratings', run_step(
            'Computing Game Control Index (GCI)',
            'calculate_gci.py'
        )))
        results.append(('Game Records', run_step(
            'Computing all-time game records (comebacks, game-winners, pace)',
            'calculate_game_records.py'
        )))
        # From the box scores, not the play-by-play: the daily replay workflow lacks those of the season being played.
        results.append(('Game Highs', run_step(
            'Ranking the best single games since 1991-92',
            'build_game_highs.py'
        )))
        results.append(('Team Highs', run_step(
            'Ranking the best single games of teams',
            'build_team_highs.py'
        )))
        # After the club pages and the game records, which write pace.json. The daily replay workflow rewrites pace.json later,
        # so the season files can be behind it for the season being played; the Seasons page reads pace.json for that season.
        results.append(('Season Pages', run_step(
            'Building the season pages (standings, playoffs, leaders)',
            'build_seasons.py'
        )))
        results.append(('League History', run_step(
            'Averaging every season for How the Game Changed',
            'build_league_history.py'
        )))
        results.append(('Aging', run_step(
            'Working out ages for How Players Age',
            'build_aging.py'
        )))
        results.append(('Home Court', run_step(
            'Working out what playing at home is worth, and the crowds',
            'build_home_court.py'
        )))
        results.append(('Awards', run_step(
            'Putting our numbers beside every award winner',
            'build_awards.py'
        )))
        results.append(('Greatest Teams', run_step(
            'Ranking every team-season',
            'build_greatest_teams.py'
        )))
        results.append(('Starts', run_step(
            'Comparing starts and replaying every season',
            'build_starts.py'
        )))
        results.append(('Local Players', run_step(
            'Counting minutes of players born in their club\'s country',
            'build_local_players.py'
        )))
        results.append(('Projections', run_step(
            'Projecting every player and testing the method on past seasons',
            'build_projections.py'
        )))
        results.append(('Transfers', run_step(
            'Listing every arrival and departure and how signings turned out',
            'build_transfers.py'
        )))
        results.append(('Scouting Report', run_step(
            'Describing how every player plays and what lasts after a move',
            'build_scouting.py'
        )))
    else:
        print(f"\n{YELLOW}⏭️  Skipping compute engines{RESET}")

    n_core = len(results)  # fetch + compute steps; failures past this point are non-fatal

    # ── PHASE 3: VISUALIZATIONS ──
    print(f"\n{BOLD}🎨 PHASE 3: Generating Visualizations{RESET}")
    
    viz_scripts = [
        ('Remaining SOS Table', 'visualize_remaining_sos.py'),
        ('Playoff Matrix', 'visualize_playoff_matrix.py'),
        ('Wins Profile Matrix', 'visualize_wins_profile.py'),
        ('Seed Distribution', 'visualize_seed_distribution.py'),
        ('Clutch Matchups', 'visualize_clutch_matchups.py'),
        ('Schedule Grid', 'visualize_schedule_grid.py'),
        ('Power Trajectory', 'visualize_power_trajectory.py'),
        ('Round Preview Card', 'visualize_round_preview.py'),
        ('MVP Ladder', 'visualize_mvp_ladder.py'),
        ('TPM vs WIR Quadrants', 'visualize_tpm_wir.py'),
        ('WIR vs PIR', 'visualize_wir.py'),
        ('WPA Leaders', 'visualize_wpa.py'),
        ('RAPM Charts', 'visualize_rapm.py'),
        ('Oracle Forecast', 'mvp_oracle.py'),
        ('Oracle Accuracy Tracker', 'oracle_accuracy_tracker.py'),
        ('Build Round Hooks', 'build_round_hooks.py'),
        ('Build Rivalry Notes', 'build_rivalry_notes.py'),
        ('Dashboard Export', 'export_dashboard_data.py'),
        ('Build Next Round', 'build_next_round.py'),
        ('Build Percentiles', 'build_percentiles.py'),
        ('Preview Pictures', 'make_previews.py'),
    ]
    
    for name, script in viz_scripts:
        if os.path.exists(script):
            results.append((name, run_step(f'Generating {name}', script)))
        else:
            print(f"{YELLOW}⚠️  {script} not found, skipping{RESET}")
    
    # ── PHASE 4: ANIMATIONS (optional, slower) ──
    if '--with-animations' in args:
        print(f"\n{BOLD}🎬 PHASE 4: Generating Animations{RESET}")
        results.append(('Standings Race GIF', run_step(
            'Generating Standings Race Animation',
            'visualize_standings_race.py'
        )))
    else:
        print(f"\n{YELLOW}⏭️  Skipping animations (use --with-animations to include){RESET}")
    
    # ── PHASE 5: GIT AUTOMATION ──
    if '--commit' in args and round_suffix:
        print(f"\n{BOLD}📦 PHASE 5: Git Automation{RESET}")
        import glob
        files_to_add = glob.glob(round_path(f"*{round_suffix}.png")) + glob.glob(round_path(f"*{round_suffix}.json"))
        # Always include the dashboard export — it doesn't carry a round suffix
        files_to_add += glob.glob('docs/data/current/*.json')
        # arena, crowd and quarter scores of every game
        files_to_add += glob.glob('data_cache/game_info_*.csv')
        # Per-season files, player, club, coach and season pages and Game Finder data (git add takes directories)
        files_to_add += [d for d in ('docs/data/percentiles', 'docs/data/players', 'docs/data/assists', 'docs/data/finder', 'docs/data/onoff', 'docs/data/possession_starts', 'docs/data/team_fouls', 'docs/data/fouls_drawn', 'docs/data/rotations', 'docs/data/lineups', 'docs/data/moments', 'docs/data/impact', 'docs/data/local_players', 'docs/data/shots', 'docs/data/clubs', 'docs/data/coaches', 'docs/data/season_pages', 'docs/data/awards', 'docs/data/series', 'docs/data/starts', 'docs/data/timeouts', 'docs/data/transfers', 'docs/data/twins', 'docs/previews', 'data_cache/eurocup/') if os.path.isdir(d)]
        files_to_add += [f for f in ('docs/data/greatest_teams.json', 'docs/data/projections.json', 'docs/data/scoring_clock.json', 'docs/data/teammate_shots.json', 'docs/data/shots_allowed.json', 'docs/data/coach_decisions.json', 'docs/data/league_history.json', 'docs/data/aging.json', 'docs/data/home_court.json', 'docs/og-image.png') if os.path.isfile(f)]
        if files_to_add:
            round_num = round_suffix.replace('_R', '')
            print(f"{CYAN}Staging {len(files_to_add)} files for Round {round_num}...{RESET}")
            subprocess.run(['git', 'add'] + files_to_add)
            
            commit_msg = f"feat(analytics): update visualizations for Round {round_num}"
            print(f"{CYAN}Committing: '{commit_msg}'{RESET}")
            git_result = subprocess.run(['git', 'commit', '-m', commit_msg], capture_output=True, text=True)
            
            if git_result.returncode == 0:
                print(f"{GREEN}✅ Git commit successful{RESET}")
                results.append(('Git Commit', True))
            else:
                print(f"{YELLOW}⚠️  Git commit output:\n{git_result.stdout}{RESET}")
                results.append(('Git Commit', False))
        else:
            print(f"{YELLOW}⚠️  No files found with suffix {round_suffix} to commit.{RESET}")
    
    # ── SUMMARY ──
    total_time = time.time() - start_time
    
    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}📊 REFRESH COMPLETE — {total_time:.1f}s total{RESET}")
    print(f"{'='*60}")
    
    passed = sum(1 for _, ok in results if ok)
    failed = sum(1 for _, ok in results if not ok)
    
    for name, ok in results:
        status = f"{GREEN}✅{RESET}" if ok else f"{RED}❌{RESET}"
        print(f"  {status} {name}")
    
    print(f"\n  {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET}")

    code = pipeline_exit_code(results, n_core)
    if code == 2:
        print(f"  {YELLOW}Only visualization/export steps failed: data outputs are safe to commit.{RESET}")
    sys.exit(code)


if __name__ == '__main__':
    main()
