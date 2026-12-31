"""Updates the site on the game night itself: waits for games to finish, then starts the Replay and refresh workflows.

    python watch_games.py             # what watch_games.yml runs
    python watch_games.py --dry-run   # says what it would do now, and stops

GitHub starts a scheduled job hours late, but a job started by another job at once. So watch_games.yml is scheduled every
hour; whichever run arrives within HORIZON of a game's end stays, asks for the schedule every POLL and starts the
updates as soon as games are over. Games that end close together share an update: each one adds some 10 MB to the
repository. The overnight runs stay as they are, for the league's corrections and for whatever goes wrong here.
"""
import json
import subprocess
import sys
import time
from collections import Counter, namedtuple
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
import xmltodict

from fetch_schedule import _download_schedule_xml
from season_config import CURRENT_SEASON, season_code

LEAGUE_TIME = ZoneInfo('Europe/Madrid')     # the schedule gives every tip-off in Central European time
PBP_URL = 'https://live.euroleague.net/api/PlaybyPlay'
QUARTERS = ('FirstQuarter', 'SecondQuarter', 'ThirdQuarter', 'ForthQuarter', 'ExtraTime')
WORKFLOWS = ('wp_replay_update.yml', 'refresh_data.yml')    # the short one first
SELF = 'watch_games.yml'

EARLIEST_END = timedelta(minutes=95)    # after tip-off; nothing is asked before
USUAL_END = timedelta(minutes=150)      # a game still going after this is not waited for by the others
GIVE_UP = timedelta(hours=5)            # after tip-off: postponed, or left to the overnight run
HORIZON = timedelta(hours=4)            # a run stays only when a game may end this soon
LIMIT = timedelta(hours=4, minutes=30)  # then a fresh run takes over: GitHub stops a job after six hours
POLL = timedelta(minutes=2)
HOLD = timedelta(minutes=8)             # how long a finished game waits for others about to end
GRACE = timedelta(minutes=15)           # how long a played game waits for the end of its play-by-play
RUN_WAIT = timedelta(minutes=45)        # for one workflow, waiting for its turn included
TRIES = 2                               # updates a game may miss before the run gives up on it

Game = namedtuple('Game', 'code tip played')


def _code(gamecode):
    return int(str(gamecode).split('_')[-1])


def _played(row):
    return str(row.get('played', '')).lower() == 'true'


def parse_games(rows):
    """Schedule rows as games, tip-off in UTC; a row without a readable time is left out."""
    games = []
    for row in rows:
        try:
            tip = datetime.strptime(f"{row['date']} {row['startime']}", '%b %d, %Y %H:%M')
            games.append(Game(_code(row['gamecode']), tip.replace(tzinfo=LEAGUE_TIME).astimezone(timezone.utc),
                              _played(row)))
        except (KeyError, TypeError, ValueError):
            continue
    return games


def has_ended(pbp):
    """Whether a play-by-play answer is of a finished game: not live, with its End Game row."""
    if not isinstance(pbp, dict) or pbp.get('Live') is not False:
        return False
    return any(play.get('PLAYTYPE', '').strip() == 'EG' for q in QUARTERS for play in pbp.get(q) or [])


class League:
    """What the league says."""

    def games(self):
        return parse_games(xmltodict.parse(_download_schedule_xml(CURRENT_SEASON))['schedule']['item'])

    def pbp_ended(self, code):
        try:
            answer = requests.get(PBP_URL, params={'gamecode': code, 'seasoncode': season_code()}, timeout=30)
            answer.raise_for_status()
            return has_ended(answer.json())
        except (requests.RequestException, ValueError):
            return False


def gh(*args, tries=3):
    """The output of a GitHub CLI command; a failure is tried again."""
    for left in range(tries - 1, -1, -1):
        done = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')
        if done.returncode == 0:
            return done.stdout
        print(f"gh {' '.join(args[:3])} failed: {done.stderr.strip()}", flush=True)
        if left:
            time.sleep(10)
    raise RuntimeError(f"gh {' '.join(args[:3])} failed {tries} times")


class Site:
    """What is published, and the workflows that publish."""

    def published(self):
        """Codes of the games in the published data: the played ones of the schedule the refresh workflow committed."""
        text = gh('api', f'repos/{{owner}}/{{repo}}/contents/schedule_{CURRENT_SEASON}.json?ref=main',
                  '-H', 'Accept: application/vnd.github.raw+json')
        return {_code(row['gamecode']) for row in json.loads(text) if _played(row)}

    def _runs(self, workflow):
        return {run['databaseId']: run for run in json.loads(gh(
            'run', 'list', '--workflow', workflow, '--event', 'workflow_dispatch', '--limit', '10',
            '--json', 'databaseId,status,conclusion'))}

    def run(self, workflow):
        """Starts a workflow and waits for it; whether it succeeded."""
        before = set(self._runs(workflow))
        gh('workflow', 'run', workflow, '--ref', 'main', tries=1)       # tried again, it could start twice
        end, mine = time.monotonic() + RUN_WAIT.total_seconds(), None
        while time.monotonic() < end:
            time.sleep(15)
            runs = self._runs(workflow)
            mine = mine or min(set(runs) - before, default=None)
            if mine in runs and runs[mine]['status'] == 'completed':
                print(f"{workflow} run {mine}: {runs[mine]['conclusion']}", flush=True)
                return runs[mine]['conclusion'] == 'success'
        print(f'{workflow}: not finished after {RUN_WAIT}', flush=True)
        return False

    def update(self):
        """Runs both workflows, the second also when the first fails; whether both succeeded."""
        fine = True
        for workflow in WORKFLOWS:
            try:
                fine = self.run(workflow) and fine
            except RuntimeError as e:
                print(e, flush=True)
                fine = False
        return fine

    def hand_over(self):
        gh('workflow', 'run', SELF, '--ref', 'main')


def watch(league, site, clock, sleep, say=print):
    """Watches until no game is left that may end within HORIZON. Returns the exit code: 0, or 1 when an update failed."""
    start, published = clock(), site.published()
    played_at, over_at, misses, failed = {}, {}, Counter(), False
    while True:
        now = clock()
        try:
            games = league.games()
        except Exception as e:      # whatever the league answers: the next try may do
            say(f'No schedule: {e!r}')
            if now - start >= LIMIT:
                return 1
            sleep(POLL)
            continue
        still_open = [g for g in games
                      if g.code not in published and now < g.tip + GIVE_UP and misses[g.code] < TRIES]
        for g in still_open:
            if g.played and g.code not in over_at:
                played_at.setdefault(g.code, now)
                if league.pbp_ended(g.code) or now - played_at[g.code] >= GRACE:
                    over_at[g.code] = now
        over = [g for g in still_open if g.code in over_at]
        going = [g for g in still_open if g.code not in over_at]
        next_end = min((g.tip + EARLIEST_END for g in going), default=None)
        if not over and (next_end is None or next_end - now > HORIZON):
            say('No game about to end.')
            return int(failed)
        if now - start >= LIMIT:
            say('Handing over to a new run.')
            site.hand_over()
            return int(failed)
        if over:
            others = [g for g in going if g.tip + EARLIEST_END <= now + HOLD and now < g.tip + USUAL_END]
            if not others or now - min(over_at[g.code] for g in over) >= HOLD:
                say(f"{now:%H:%M} UTC, over: games {', '.join(str(g.code) for g in over)}. Updating the site.")
                failed = not site.update() or failed
                published = site.published()
                for g in over:
                    if g.code not in published:
                        misses[g.code] += 1
                        failed = True
                        say(f'Game {g.code} is not in the published data.')
                continue
            sleep(POLL)
        else:
            sleep(min(max(next_end - now, POLL), start + LIMIT - now))


def dry_run():
    now, games, published = datetime.now(timezone.utc), League().games(), Site().published()
    print(f'{len(games)} games, {len(published)} published')
    for g in sorted((g for g in games if g.code not in published and g.tip > now - GIVE_UP), key=lambda g: g.tip)[:10]:
        print(f'  game {g.code}: tip-off {g.tip:%Y-%m-%d %H:%M} UTC, played: {g.played}, '
              f'watched from {g.tip + EARLIEST_END - HORIZON:%Y-%m-%d %H:%M}')


def main():
    if '--dry-run' in sys.argv[1:]:
        dry_run()
        return 0
    return watch(League(), Site(), lambda: datetime.now(timezone.utc), lambda d: time.sleep(max(d.total_seconds(), 0)),
                 lambda text: print(text, flush=True))


if __name__ == '__main__':
    sys.exit(main())
