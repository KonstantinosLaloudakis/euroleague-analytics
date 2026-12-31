"""watch_games.py: when a game night's updates start, on a clock of our own."""
import os
import re
from datetime import datetime, timedelta, timezone

import watch_games as w

FLOWS = os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows')
TIP = datetime(2030, 1, 10, 19, 0, tzinfo=timezone.utc)


def minutes(n):
    return timedelta(minutes=n)


class Night:
    """A clock, a league and a site: `ends` = {code: (tip-off, end)} in minutes after TIP, end None = never."""

    def __init__(self, ends, start=0, published=(), pbp_late=0, update_takes=20, misses=(), fine=True):
        self.ends, self.now, self.out = ends, TIP + minutes(start), set(published)
        self.pbp_late, self.update_takes, self.misses, self.fine = pbp_late, update_takes, set(misses), fine
        self.updates, self.handed_over, self.asked = [], False, 0

    def _over(self, code, late=0):
        end = self.ends[code][1]
        return end is not None and self.now >= TIP + minutes(end + late)

    def games(self):
        self.asked += 1
        return [w.Game(c, TIP + minutes(tip), self._over(c)) for c, (tip, _) in self.ends.items()]

    def pbp_ended(self, code):
        return self._over(code, self.pbp_late)

    def published(self):
        return set(self.out)

    def update(self):
        self.updates.append((self.now - TIP) // minutes(1))
        self.out |= {c for c in self.ends if self._over(c)} - self.misses
        self.now += minutes(self.update_takes)
        return self.fine

    def hand_over(self):
        self.handed_over = True

    def sleep(self, span):
        assert span > timedelta(0)
        self.now += span

    def watch(self):
        return w.watch(self, self, lambda: self.now, self.sleep, lambda text: None)


def test_a_game_is_updated_within_minutes_of_its_end():
    night = Night({1: (0, 118)})
    assert night.watch() == 0
    assert len(night.updates) == 1 and 118 <= night.updates[0] <= 120
    assert night.out == {1}


def test_nothing_is_asked_while_the_game_cannot_be_over():
    night = Night({1: (0, 118)}, start=-100)
    night.watch()
    assert night.asked < 20


def test_games_that_end_together_share_an_update():
    night = Night({1: (0, 118), 2: (0, 123)})
    night.watch()
    assert len(night.updates) == 1 and night.out == {1, 2}


def test_a_finished_game_does_not_wait_long_for_a_slow_one():
    night = Night({1: (0, 110), 2: (0, 145)})
    night.watch()
    assert night.updates[0] <= 120 and len(night.updates) == 2 and night.out == {1, 2}


def test_a_game_that_ends_during_an_update_gets_the_next():
    night = Night({1: (0, 110), 2: (30, 145)}, update_takes=40)
    night.watch()
    assert len(night.updates) == 2 and night.out == {1, 2}


def test_the_play_by_play_must_have_ended_but_not_for_ever():
    night = Night({1: (0, 118)}, pbp_late=6)
    night.watch()
    assert 124 <= night.updates[0] <= 126
    night = Night({1: (0, 118)}, pbp_late=1000)
    night.watch()
    assert 133 <= night.updates[0] <= 135


def test_without_a_game_soon_the_run_ends_at_once():
    for ends, kw in (({}, {}), ({1: (600, 720)}, {}), ({1: (0, 118)}, {'start': 130, 'published': [1]})):
        night = Night(ends, **kw)
        assert night.watch() == 0
        assert night.asked == 1 and not night.updates and not night.handed_over


def test_a_postponed_game_is_given_up():
    night = Night({1: (0, None)}, start=90)
    assert night.watch() == 0
    assert not night.updates and night.now <= TIP + w.GIVE_UP + w.POLL


def test_an_update_that_misses_a_game_is_tried_again_then_left_to_the_overnight_run():
    night = Night({1: (0, 118)}, misses=[1])
    assert night.watch() == 1
    assert len(night.updates) == w.TRIES


def test_a_failed_workflow_marks_the_run():
    assert Night({1: (0, 118)}, fine=False).watch() == 1


def test_a_long_night_is_handed_over_before_github_stops_the_job():
    night = Night({1: (0, 118), 2: (180, 298)}, start=-100)
    night.watch()
    assert night.handed_over and 1 in night.out
    # the longest wait plus the last update stay within the job's time
    job = minutes(int(re.search(r'timeout-minutes: (\d+)', _flow(w.SELF))[1]))
    assert w.LIMIT + minutes(20) < job < timedelta(hours=6)


def test_a_league_that_does_not_answer_is_asked_again():
    night = Night({1: (0, 118)}, start=110)
    answer, down = night.games, [True, True]
    night.games = lambda: down.pop() / 0 if down else answer()
    assert night.watch() == 0 and night.out == {1}


def test_tip_offs_are_central_european_time():
    row = {'date': 'Jan 10, 2030', 'startime': '20:00', 'gamecode': 'E2029_7', 'played': 'false'}
    summer = dict(row, date='Sep 24, 2030', played='true')
    assert w.parse_games([row, summer, {'gamecode': 'E2029_8'}, dict(row, startime='')]) == [
        w.Game(7, TIP, False), w.Game(7, datetime(2030, 9, 24, 18, 0, tzinfo=timezone.utc), True)]


def test_a_play_by_play_has_ended_with_its_last_row():
    over = {'Live': False, 'ForthQuarter': [{'PLAYTYPE': '2FGM'}, {'PLAYTYPE': 'EG'}], 'ExtraTime': None}
    assert w.has_ended(over)
    assert w.has_ended({'Live': False, 'ForthQuarter': [], 'ExtraTime': [{'PLAYTYPE': 'EG '}]})
    assert not w.has_ended(dict(over, Live=True))
    assert not w.has_ended({'Live': False, 'ForthQuarter': [{'PLAYTYPE': '2FGM'}]})
    assert not w.has_ended(None)


def _flow(name):
    with open(os.path.join(FLOWS, name), encoding='utf-8') as f:
        return f.read()


def test_the_watcher_can_start_the_workflows_it_names():
    assert re.search(r'^      actions: write', _flow(w.SELF), re.M)
    for name in (*w.WORKFLOWS, w.SELF):
        assert re.search(r'^  workflow_dispatch:', _flow(name), re.M)


def test_the_data_workflows_take_turns():
    turns = {name: re.search(r'^concurrency:\n  group: (\S+)\n  cancel-in-progress: false$', _flow(name), re.M)[1]
             for name in (*w.WORKFLOWS, w.SELF)}
    assert len({turns[name] for name in w.WORKFLOWS}) == 1 and turns[w.SELF] not in {turns[name] for name in w.WORKFLOWS}


def test_the_replay_run_takes_a_new_schedule_first():
    text = _flow('wp_replay_update.yml')
    assert 0 < text.index('fetch_schedule.py --force') < text.index('python fetch_all_seasons.py')
