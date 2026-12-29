import re

import pytest

import clubs
import coach_pages as cp
import season_story
import seasons
from season_config import COMPLETED_SEASONS, CURRENT_SEASON
from tests.test_clubs import real  # noqa: F401  (a fixture)


def team(code, rank, finish='rs', w=20, l=10, place=None, **more):
    expelled = finish == 'expelled'
    return {'code': code, 'rank': None if expelled else rank, 'rating': None if expelled else 20.0 - rank, 'finish': finish,
            'reached': {'expelled': None, 'stopped': 'rs', 'playing': 'rs'}.get(finish, finish), 'w': w, 'l': l, 'gp': w + l,
            'place': place, **more}


def final(winner, loser, a=80, b=70, ot=0):
    return {'winner': winner, 'loser': loser, 'score': [a, b], 'ot': ot}


OTHERS = {2008: final('XXX', 'YYY', 90, 60), 2009: final('XXX', 'YYY', 71, 70), 2010: final('XXX', 'YYY', 80, 75)}
P1 = {'code': 'P1', 'name': 'ONE, P', 'team': 'EEE', 'teams': ['EEE'], 'gp': 25, 'v': 20.4}


def season(champion=1, runner_up=2, others=(3, 4), result=(80, 70), ot=0, finals=OTHERS, leaders=(P1,), year=2012, out='po', more=()):
    """A finished season: champion AAA, runner-up BBB, semifinalists CCC and DDD with these rating ranks; EEE is `out` earlier."""
    ranks = {'AAA': champion, 'BBB': runner_up, 'CCC': others[0], 'DDD': others[1]}
    free = min(set(range(1, 6)) - set(ranks.values()))
    teams = [team('AAA', champion, 'title'), team('BBB', runner_up, 'final'), team('CCC', others[0], 'ff'),
             team('DDD', others[1], 'ff'), team('EEE', free, out), *more]
    return {'season': year, 'status': 'done', 'teams': sorted(teams, key=lambda t: t['rank'] or 99),
            'finals': {**finals, year: final('AAA', 'BBB', *result, ot)}, 'scorers': list(leaders)}


def told(data):
    return {f['kind']: f['text'] for f in season_story.summary(data)}


def kinds(data):
    return [f['kind'] for f in season_story.summary(data)]


# ── 2000-01: a final series and no Final Four ──

def season_2000(others=(3, 4), out='ts', runner_up=2):
    data = season(1, runner_up, others, year=2000, out=out, finals=OTHERS)
    data['finals'][2000] = {'winner': 'AAA', 'loser': 'BBB', 'score': [3, 2], 'ot': 1, 'best_of': 5}
    return data


def test_a_final_series():
    out = told(season_2000())
    assert out['title'] == '{t:AAA} won the title, beating {t:BBB} 3-2 in the final series.'
    assert 'final' not in out                 # neither closest nor in overtime


def test_a_final_series_counts_for_no_other_finals_superlative():
    data = season(result=(101, 70), finals={**OTHERS, 2000: {'winner': 'X', 'loser': 'Y', 'score': [3, 2], 'ot': 1,
                                                            'best_of': 5}})
    assert told(data)['final'] == 'It was the most one-sided final since 2000-01.'
    data = season(result=(71, 70), ot=1, finals={2000: {'winner': 'X', 'loser': 'Y', 'score': [3, 2], 'ot': 1, 'best_of': 5}})
    assert told(data)['final'] == 'It was the only final since 2000-01 that went to overtime.'


@pytest.mark.parametrize('reached, said', [('ts', 'lost in the round of 16'), ('po', 'lost in the quarterfinals'),
                                           ('ff', 'lost in the semifinals')])
def test_where_the_best_team_of_2000_went_out(reached, said):
    data = season_2000(others=(2, 3), out=reached, runner_up=4)
    data['teams'] = [t for t in data['teams'] if t['code'] != 'EEE'] + [team('EEE', 1, reached)]
    data['teams'] = sorted([{**t, 'rank': 5} if t['code'] == 'AAA' else t for t in data['teams']], key=lambda t: t['rank'])
    assert told(data)['best'] == f'The best rating belonged to {{t:EEE}}, which {said}.'


def test_no_final_four_in_2000():
    out = told(season_2000(others=(3, 9)))
    assert out['surprise'] == 'The biggest surprise among the last four was {t:DDD}, rated only 9th in the league.'
    out = told(season_2000(runner_up=8, others=(3, 4)))
    assert out['surprise'] == 'The losing finalist was the surprise among the last four, rated only 8th in the league.'
    assert not any('Final Four' in t for t in out.values())


# ── the champion ──

def test_champion():
    out = season_story.summary(season())
    assert out[0] == {'kind': 'title', 'season': 2012, 'weight': season_story.WEIGHTS['title'],
                      'text': '{t:AAA} won the title, beating {t:BBB} 80-70 in the final.'}
    assert [f['kind'] for f in out] == ['title', 'scorer']         # nothing else worth telling


@pytest.mark.parametrize('rank, said', [(1, ''), (2, ''), (3, ' with only the 3rd-best rating in the league'),
                                        (6, ' with only the 6th-best rating in the league')])
def test_the_champions_rank_is_told_from_third_on(rank, said):
    ranks = [r for r in (1, 2, 3, 4) if r != rank]
    assert told(season(rank, ranks[0], ranks[1:3]))['title'] == f'{{t:AAA}} won the title{said}, beating {{t:BBB}} 80-70 in the final.'


@pytest.mark.parametrize('margin, verb', [(3, 'edging'), (4, 'beating')])
def test_a_close_final_is_edged(margin, verb):
    assert f', {verb} {{t:BBB}} ' in told(season(result=(70 + margin, 70)))['title']


# ── the best team ──

@pytest.mark.parametrize('out, how', [('po', 'lost in the quarterfinals'), ('pi', 'lost in the play-in'),
                                      ('ts', 'went out in the Top 16'), ('rs', 'went out in the regular season')])
def test_the_best_team_went_out_early(out, how):
    assert told(season(2, 3, (4, 5), out=out))['best'] == f'The best rating belonged to {{t:EEE}}, which {how}.'


def test_the_best_team_missed_the_playoffs_after_the_top_16_was_gone():
    data = season(2, 3, (4, 5), out='rs', year=clubs.LAST_TOP16 + 1)
    assert told(data)['best'] == 'The best rating belonged to {t:EEE}, which missed the playoffs.'


def test_the_best_team_at_the_final_four():
    assert told(season(2, 3, (1, 4)))['best'] == 'The best rating belonged to {t:CCC}, which lost in the semifinals.'
    assert told(season(2, 1))['best'] == 'The losing finalist had the best rating in the league.'
    assert 'best' not in told(season(1))


# ── the surprise ──

@pytest.mark.parametrize('rank, said', [(6, False), (7, True), (10, True)])
def test_the_surprise_is_the_lowest_rated_team_from_seventh_on(rank, said):
    out = told(season(others=(5, rank)))
    assert out.get('surprise') == (f'The biggest surprise of the Final Four was {{t:DDD}}, rated only {rank}th in the league.' if said else None)


def test_only_the_lowest_of_two_surprises():
    out = told(season(others=(9, 7)))
    assert '{t:CCC}, rated only 9th' in out['surprise'] and '{t:DDD}' not in ' '.join(out.values())


def test_a_surprising_finalist_and_a_surprising_champion():
    assert told(season(1, 10))['surprise'] == 'The losing finalist was the surprise of the Final Four, rated only 10th in the league.'
    assert 'surprise' not in told(season(8, 2, (7, 1)))         # the first sentence has said it


# ── the final ──

def test_a_close_final_among_the_others():
    assert told(season(result=(71, 70)))['final'] == 'It was one of two finals since 2000-01 decided by a single point.'
    assert told(season(result=(73, 70)))['final'] == 'It was one of two finals since 2000-01 decided by three points or fewer.'
    assert told(season(result=(71, 70), finals={2008: OTHERS[2008]}))['final'] == 'It was the closest final since 2000-01.'
    assert 'final' not in told(season(result=(74, 70)))


def test_overtime():
    assert told(season(ot=1))['final'] == 'It was the only final since 2000-01 that went to overtime.'
    finals = {**OTHERS, 2011: final('XXX', 'YYY', 90, 80, 2)}
    assert told(season(result=(71, 70), ot=1, finals=finals))['final'] == 'It was one of two finals since 2000-01 that went to overtime.'


def test_the_most_one_sided_final():
    assert told(season(result=(101, 70)))['final'] == 'It was the most one-sided final since 2000-01.'
    assert told(season(result=(100, 70)))['final'] == 'No final since 2000-01 has had a bigger winning margin.'      # as big as another
    assert 'final' not in told(season(result=(99, 70)))
    assert 'final' not in told(season(result=(99, 70), finals={}))         # nothing to compare it with


# ── the scoring leader ──

def test_scorer():
    assert told(season())['scorer'] == '{p:P1} of {t:EEE} led the league in scoring with 20.4 points per game over 25 games.'
    two = {**P1, 'teams': ['EEE', 'BBB']}
    assert '{p:P1} of {t:EEE} and {t:BBB} led' in told(season(leaders=[two]))['scorer']
    assert 'scorer' not in told(season(leaders=[]))


def test_scorers_who_are_level_are_all_named():
    def n(k):
        return [{**P1, 'code': f'P{i}', 'team': t, 'teams': [t]} for i, t in zip(range(1, k + 1), ('EEE', 'BBB', 'CCC', 'DDD'))]
    assert told(season(leaders=n(2)))['scorer'] == (
        '{p:P1} of {t:EEE} and {p:P2} of {t:BBB} led the league in scoring, both with 20.4 points per game.')
    assert told(season(leaders=n(3)))['scorer'].endswith('{p:P3} of {t:CCC} led the league in scoring, all with 20.4 points per game.')
    assert 'scorer' not in told(season(leaders=n(4)))


# ── special seasons ──

def test_the_stopped_season():
    teams = [team('AAA', 1, 'stopped', 24, 4, place=1), team('BBB', 2, 'stopped', 22, 6, place=2)]
    data = {'season': clubs.STOPPED, 'status': 'stopped', 'teams': teams, 'finals': OTHERS, 'scorers': [P1]}
    assert [f['text'] for f in season_story.summary(data)] == [
        'The season was stopped after 28 rounds, without playoffs or a champion.',
        '{t:AAA} was top of the table at 24-4 and also had the best rating.',
        '{p:P1} of {t:EEE} led the league in scoring with 20.4 points per game over 25 games.']
    teams[0]['place'], teams[1]['place'] = 2, 1
    assert [f['text'] for f in season_story.summary(data)][1:3] == [
        '{t:BBB} was top of the table at 22-6.', 'The best rating belonged to {t:AAA}.']
    teams[1]['place'] = None
    assert kinds(data) == ['stopped', 'best', 'scorer']


def test_the_expulsion():
    data = season(more=[team('ZZZ', None, 'expelled'), team('YYY', None, 'expelled')], year=2021)
    assert told(data)['expelled'] == 'The league expelled {t:YYY} and {t:ZZZ} during the season and annulled their results.'
    one = season(more=[team('ZZZ', None, 'expelled')], year=2021)
    assert told(one)['expelled'].endswith('expelled {t:ZZZ} during the season and annulled its results.')


def test_five_sentences_at_most_in_reading_order():
    data = season(4, 1, (3, 9), result=(71, 70), more=[team('ZZZ', None, 'expelled')])
    assert kinds(data) == ['title', 'best', 'surprise', 'expelled', 'scorer']      # the final is the least of the six
    data['teams'].pop()
    assert kinds(data) == ['title', 'final', 'best', 'surprise', 'scorer']


# ── a season in progress ──

def playing(*teams, leaders=(P1,), finals=OTHERS, regular=None):
    """regular: {team: (w, l)} where the regular season differs from the season's record."""
    return {'season': 2026, 'status': 'playing', 'teams': list(teams), 'finals': finals, 'scorers': list(leaders),
            'regular': {t['code']: list((regular or {}).get(t['code'], (t['w'], t['l']))) for t in teams}}


def test_this_season_so_far():
    data = playing(team('AAA', 1, 'playing', 15, 4), team('BBB', 2, 'playing', 14, 5))
    assert [f['text'] for f in season_story.summary(data)] == [
        '{t:AAA} has the best record so far, 15-4, and also the best rating.',
        '{p:P1} of {t:EEE} leads the league in scoring so far with 20.4 points per game over 25 games.']
    data = playing(team('BBB', 1, 'playing', 14, 5), team('AAA', 2, 'playing', 14, 4))
    assert [f['text'] for f in season_story.summary(data)][:2] == ['{t:AAA} has the best record so far, 14-4.',
                                                                   '{t:BBB} has the best rating so far.']


def test_a_shared_best_record():
    def teams(n, places=(4, 3, 2, 1)):
        return ([team(c, i, 'playing', 6, 2, place=p) for i, (c, p) in enumerate(zip(('AAA', 'BBB', 'CCC', 'DDD')[:n], places), 1)]
                + [team('EEE', 9, 'playing', 7, 3, place=5)])
    assert told(playing(*teams(2)))['record'] == '{t:BBB} and {t:AAA} share the best record so far, 6-2.'       # as in the table
    assert told(playing(*teams(2, (None, None))))['record'] == '{t:AAA} and {t:BBB} share the best record so far, 6-2.'
    assert told(playing(*teams(2)))['best'] == '{t:AAA} has the best rating so far.'
    assert told(playing(*teams(4)))['record'] == 'Four teams share the best record so far, 6-2.'
    # as good a share of wins from more games
    assert told(playing(team('AAA', 1, 'playing', 6, 3), team('BBB', 2, 'playing', 4, 2)))['record'] == (
        '{t:AAA} (6-3) and {t:BBB} (4-2) share the best record so far.')


def after(*regular, ranks=(1, 2), **more):
    """After the regular season: BBB has won more since; CCC is out."""
    return playing(team('AAA', ranks[0], 'playing', 27, 15, reached='ff'), team('BBB', ranks[1], 'playing', 30, 12, reached='ff'),
                   team('CCC', 3, 'rs', 10, 28), regular=dict(zip(('AAA', 'BBB', 'CCC'), regular)), **more)


def test_the_record_is_that_of_the_regular_season():
    data = after((26, 12), (25, 13), (10, 28))
    assert told(data)['record'] == '{t:AAA} finished the regular season with the best record, 26-12, and has the best rating so far.'
    assert kinds(data) == ['record', 'scorer']
    out = told(after((26, 12), (25, 13), (10, 28), ranks=(2, 1)))
    assert out['record'] == '{t:AAA} finished the regular season with the best record, 26-12.'
    assert out['best'] == '{t:BBB} has the best rating so far.'
    assert told(after((26, 12), (26, 12), (10, 28)))['record'] == (
        '{t:AAA} and {t:BBB} finished the regular season with the best record, 26-12.')


def test_the_regular_season_is_over_when_teams_are_out_and_all_have_played_as_many_games():
    assert 'so far, 26-11' in told(after((26, 11), (25, 13), (10, 28)))['record']      # a box score is missing
    before = playing(team('AAA', 1, 'playing', 26, 12), team('BBB', 2, 'playing', 20, 18))
    assert 'so far, 26-12' in told(before)['record']
    play_in = playing(team('AAA', 1, 'playing', 26, 12), team('BBB', 2, 'playing', 21, 18, reached='pi'), regular={'BBB': (20, 18)})
    assert 'finished' in told(play_in)['record']


def test_nothing_before_every_team_has_five_games():
    def at(gp):
        return playing(team('AAA', 1, 'playing', 6, 0), team('BBB', 2, 'playing', 0, gp))
    assert season_story.summary(at(4)) == [] and kinds(at(5)) == ['record', 'scorer']
    assert season_story.summary(playing()) == []


def test_a_season_in_progress_says_nothing_about_its_end():
    """Between the semifinals and the final."""
    data = playing(team('AAA', 2, 'playing', 30, 9, reached='ff'), team('BBB', 9, 'playing', 25, 14, reached='ff'),
                   team('CCC', 1, 'ff', 29, 10), team('DDD', 8, 'ff', 22, 17), team('EEE', 3, 'rs', 10, 28),
                   regular={'AAA': (27, 11), 'BBB': (24, 14), 'CCC': (26, 12), 'DDD': (20, 18)})
    assert kinds(data) == ['record', 'best', 'scorer']
    assert told(data)['record'] == '{t:AAA} finished the regular season with the best record, 27-11.'
    assert 'so far' in told(data)['best'] and 'so far' in told(data)['scorer']


def test_a_season_that_has_just_ended_is_told_like_the_others():
    assert kinds({**season(3, 1), 'season': 2026, 'finals': {**OTHERS, 2026: final('AAA', 'BBB')}}) == ['title', 'best', 'scorer']


# ── the real seasons ──

@pytest.fixture(scope='module')
def summaries(real):  # noqa: F811
    pg, tg, rows = real
    played = sorted(int(s) for s in tg['season'].unique())
    finals = {s: f for s in played for f in [seasons.final(s, pg, tg)] if f}
    return {s: season_story.summary({
        'season': s, 'status': seasons.status(s, tg, CURRENT_SEASON), 'teams': seasons.teams(s, rows), 'finals': finals,
        'scorers': seasons.scorers(pg, tg, s), 'regular': clubs.regular_records(tg, s)}) for s in played}


def test_real_summaries_are_clean(real, summaries):  # noqa: F811
    for s, facts in summaries.items():
        assert len(facts) <= 5 and (len(facts) >= 2 or s == CURRENT_SEASON), s
        said = ' '.join(f['text'] for f in facts)
        assert not re.search(r'None|nan|  |@| ,|\.\.|,\.|\b(he|she|his|her)\b', said), (s, said)
        assert '{' not in re.sub(r'\{t:[A-Z]{3}\}|\{p:\w+\}', '', said), (s, said)
        there = set(real[1][real[1]['season'] == s]['team'])
        assert set(re.findall(r'\{t:(\w+)\}', said)) <= there, s
        for f in facts:
            assert (f['text'][0] == '{' or f['text'][0].isupper()) and f['text'].endswith('.') and f['season'] == s, (s, f)
        if s in COMPLETED_SEASONS:
            assert 'so far' not in said, s
        assert len({f['kind'] for f in facts}) == len(facts), s


def raw_final(pg, s):
    """(winner, loser, points, points, overtime) of the season's final, from the box scores alone: the last Final Four game of
    the team that won twice there. None without one."""
    g = pg[(pg['season'] == s) & (pg['phase'] == 'FF')].drop_duplicates(['gamecode', 'team'])
    wins = g[g['won']].groupby('team').size()
    if not (wins == 2).any():
        return None
    r = g[g['team'] == wins[wins == 2].index[0]].sort_values(['date', 'gamecode']).iloc[-1]
    minutes = pg[(pg['season'] == s) & (pg['gamecode'] == r['gamecode'])].groupby('team')['minutes'].sum().min()
    return r['team'], r['opp'], int(r['team_pts']), int(r['opp_pts']), minutes > 210


def said_of_the_final(margin, ot, margins, overtimes):
    """The whole sentence that belongs to a final, None for one without."""
    words = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', *map(str, range(11, 99))]
    if ot:
        return ('It was the only final since 2000-01 that went to overtime.' if overtimes == 1 else
                f'It was one of {words[overtimes]} finals since 2000-01 that went to overtime.')
    if margin <= 3:
        n = sum(m <= margin for m in margins)
        return ('It was the closest final since 2000-01.' if n == 1 else f'It was one of {words[n]} finals since 2000-01 decided by '
                + ('a single point.' if margin == 1 else f'{words[margin]} points or fewer.'))
    if margin == max(margins):
        return ('It was the most one-sided final since 2000-01.' if margins.count(margin) == 1 else
                'No final since 2000-01 has had a bigger winning margin.')
    return None


def test_every_number_of_the_real_summaries(real, summaries):  # noqa: F811
    """Recomputed from the box scores."""
    pg, tg, _ = real
    rated = clubs.ratings(tg)
    finals = {s: f for s in summaries for f in [raw_final(pg, s)] if f}
    assert set(COMPLETED_SEASONS) - set(finals) == {2019}
    margins = [f[2] - f[3] for f in finals.values()]
    for s in [s for s in summaries if s in finals or s == 2019]:
        out = {f['kind']: f['text'] for f in summaries[s]}
        rank = {t: r['rank'] for (y, t), r in rated.items() if y == s}
        best = min(rank, key=rank.get)
        if s != 2019:
            won, lost, a, b, ot = finals[s]
            assert out['title'].startswith(f'{{t:{won}}} won the title') and f'{{t:{lost}}} {a}-{b} in the final.' in out['title']
            nth = re.findall(r'only the (\d+)', out['title'])
            assert nth == ([str(rank[won])] if rank[won] >= 3 else []), s
            assert ('best' in out) == (best != won) and (
                best == won or ('losing finalist' if best == lost else f'{{t:{best}}}') in out['best']), s
            four = set(pg[(pg['season'] == s) & (pg['phase'] == 'FF')]['team'])
            low = max(four, key=rank.get)
            assert ('surprise' in out) == (rank[low] >= 7 and low != won), s
            if 'surprise' in out:
                assert ('The losing finalist was the surprise' if low == lost else f'{{t:{low}}}') in out['surprise']
                assert f'rated only {rank[low]}th in the league' in out['surprise'], s
            assert out.get('final') == said_of_the_final(a - b, ot, margins, sum(f[4] for f in finals.values())), s
        mine = pg[pg['season'] == s]
        avg = mine.groupby('player_id')['pts'].agg(['sum', 'size'])
        most = mine.groupby('team')['gamecode'].nunique().max()
        enough = avg[2 * avg['size'] >= most]
        top = (enough['sum'] / enough['size']).max()
        level = set(enough[enough['sum'] / enough['size'] == top].index)
        assert set(re.findall(r'\{p:(\w+)\}', out['scorer'])) == level, s
        assert float(re.findall(r'with ([\d.]+) points', out['scorer'])[0]) == pytest.approx(top, abs=0.0501)
        if len(level) == 1:
            assert f"over {avg.loc[level.pop(), 'size']} games" in out['scorer']
    assert {s for s, facts in summaries.items() if any(f['kind'] == 'expelled' for f in facts)} == {2021}


def test_a_season_cut_after_its_semifinals(real):  # noqa: F811
    """2025-26 as it stood before the final: the table said 26-12 for the team that had won 30 games."""
    pg, tg, _ = real
    last = tg[(tg['season'] == 2025) & (tg['phase'] == 'FF')]['date'].max()
    tg = tg[(tg['season'] == 2025) & (tg['date'] < last)]
    pg = pg[(pg['season'] == 2025) & (pg['date'] < last)]
    rows = clubs.season_rows(tg, {}, 2025, cp.still_playing(tg, 2025))
    facts = season_story.summary({'season': 2025, 'status': seasons.status(2025, tg, 2025), 'teams': seasons.teams(2025, rows),
                                  'finals': {}, 'scorers': seasons.scorers(pg, tg, 2025), 'regular': clubs.regular_records(tg, 2025)})
    assert facts[0]['text'].startswith('{t:OLY} finished the regular season with the best record, 26-12')


def test_known_summaries(summaries):
    out = {f['kind']: f['text'] for f in summaries[2011]}
    assert out['title'] == '{t:OLY} won the title with only the 6th-best rating in the league, edging {t:CSK} 62-61 in the final.'
    assert out['best'] == 'The losing finalist had the best rating in the league.'
    assert [f['text'] for f in summaries[2019]][:2] == [
        'The season was stopped after 28 rounds, without playoffs or a champion.',
        '{t:IST} was top of the table at 24-4 and also had the best rating.']
    expelled = next(f['text'] for f in summaries[2021] if f['kind'] == 'expelled')
    assert expelled == 'The league expelled {t:CSK}, {t:DYR} and {t:UNK} during the season and annulled their results.'


# ── The SuproLeague ──

def test_the_supro_season_is_named_and_has_a_final_four():
    data = season(1, 2, (3, 9), year=2000, out='ts')
    data['comp'] = 'S'
    out = told(data)
    assert out['title'] == '{t:AAA} won the 2000-01 SuproLeague, beating {t:BBB} 80-70 in the final.'
    assert 'final' not in out       # the superlatives compare the finals of the EuroLeague
    assert out['surprise'] == 'The biggest surprise of the Final Four was {t:DDD}, rated only 9th in the SuproLeague.'
    assert 'led the SuproLeague in scoring' in out['scorer']


def test_a_low_rated_supro_champion():
    data = season(7, year=2000)
    data['comp'] = 'S'
    assert told(data)['title'] == ('{t:AAA} won the 2000-01 SuproLeague with only the 7th-best rating in the '
                                   'SuproLeague, beating {t:BBB} 80-70 in the final.')
