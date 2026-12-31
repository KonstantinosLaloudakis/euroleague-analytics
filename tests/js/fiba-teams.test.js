/* FIBA's seasons (1991-92 to 1999-2000) on the club, season, series, awards, head-to-head and hub pages. */
const test = require('node:test');
const assert = require('node:assert/strict');
const K = require('../../docs/constants.js');
const C = require('../../docs/clubs-core.js');
const S = require('../../docs/seasons-core.js');
const SR = require('../../docs/series-core.js');
const H = require('../../docs/hub-hooks.js');
const { json, open } = require('./page-harness.js');

const seasons = (q, files) => open({ page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' }, q, files);
const series = (q, files) => open({ page: 'series.html', body: 'series-root', title: 'sr-back', sub: 'sr-sub' }, q, files);
const clubs = (q, files) => open({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q, files);
const awards = () => open({ page: 'awards.html', body: 'aw-body', busy: false }, '?award=most');
const NINE = [1991, 1992, 1993, 1994, 1995, 1996, 1997, 1998, 1999];
const BROKEN = /NaN|>null<|null-null|\bnull\b|undefined/;
const FIBA_LINK = /1991-92 to 1999-2000: statistics by <a href="https:\/\/www\.fiba\.basketball\/en\/history\/112-fiba-mens-european-club-competitions-tier-1\/(\d+)"/;
const text = html => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');

test('a round of 16 of 1996-97 is not called a Top 16; 1991-92 has no such column entry', () => {
  assert.equal(C.finishText('ts', 'ts', 1996), 'Round of 16');
  assert.equal(C.finishText('ts', 'ts', 2008), 'Top 16');
  assert.equal(C.tiles({ totals: { w: 1, l: 1, gp: 2, po: [0, 0], ff: 0 }, seasons: [{ season: 1996, reached: 'ts', finish: 'ts' }] }).pop().value, 'Round of 16');
  const rounds = y => S.playoffRounds(y, json('season_pages/' + y + '.json').series).map(g => g.title);
  assert.ok(rounds(1996).includes('Round of 16'));
  assert.ok(!rounds(1991).includes('Round of 16'));
});

test('a best finish of rounds of 16 alone is not called a Top 16', async () => {
  const best = seasons => C.tiles({ totals: { w: 1, l: 1, gp: 2, po: [0, 0], ff: 0 },
    seasons: seasons.map(season => ({ season, reached: 'ts', finish: 'ts' })) }).pop().value;
  assert.equal(best([2000, 1999]), 'Round of 16');
  assert.equal(best([2000]), 'Round of 16');
  assert.equal(best([2008, 2000, 1999]), 'Top 16');
  // the same seasons, another stage: 2000-01 had semifinals, the SuproLeague a Final Four
  assert.equal(C.stageWord('ff', [{ season: 2000 }]), 'Semifinals');
  assert.equal(C.stageWord('ff', [{ season: 2000 }, { season: 1999 }]), 'Final Four');
  assert.match((await clubs('?team=BUD')).body, /Round of 16<\/[^]{0,60}Best finish/);
});

test('the group tables of 1999-00 say that they count 16 games; those of 1995-96 do not', async () => {
  const line = /Two group stages: 10 games, then 6 in new groups\. The tables count all 16\./;
  assert.match((await seasons('?season=1999')).body, line);
  const older = (await seasons('?season=1995')).body;
  assert.doesNotMatch(older, line);
  assert.match(older, /Places and records worked out from the games, regular season\./);
});

test('a season page of the nine credits FIBA and has no Replay, coach or impact part', async () => {
  for (const year of NINE) {
    const p = await seasons('?season=' + year);
    assert.deepEqual(p.errors, [], String(year));
    assert.equal(FIBA_LINK.exec(p.body)[1], String(2159 + year - 1991));
    assert.doesNotMatch(p.body, /replay\.html|coaches\.html|id="sn-tab-impact"|id="sn-tab-pir"|how-impact|sn-league-h/);
    assert.doesNotMatch(p.body, BROKEN);
    assert.ok(!p.asked.includes('starts/' + year + '.json'), String(year));
  }
  assert.doesNotMatch((await seasons('?season=2000')).body, /FIBA/);
});

test('the notes of a season of the nine say who ran it and what is missing', async () => {
  const first = text((await seasons('?season=1991')).body);
  assert.match(first, /FIBA ran the competition, called the European League until 1995-96 and the EuroLeague from 1996-97\./);
  assert.match(first, /no PIR, plus-minus, starters, coaches or blocks/);
  assert.match(first, /Aris’s team figures are left out\./);
  assert.match(first, /Two of Partizan’s games have no box score, so they count for the clubs and not for the players\./);
  assert.doesNotMatch((await seasons('?season=1995')).body, /team figures are left out|no box score/);
});

test('a club row has the FIBA mark, its totals the note, and Barcelona 1996-97 says why it has no team figures', async () => {
  assert.equal(C.seasonCellText({ season: 1996 }), '<span>1996-97<br>' + K.FIBA_MARK + '</span>');
  const all = await clubs('?team=BAR');
  assert.ok(all.body.includes('1996-97<br>' + K.FIBA_MARK));
  assert.match(all.body, /Includes FIBA’s seasons, 1991-92 to 1999-2000\./);
  assert.match(all.body, /since 1991-92/);
  assert.match(all.body, /FIBA’s seasons name no coaches\./);
  assert.match(all.body, /FIBA’s games have no blocks and no PIR/);
  assert.match(all.el('cl-sub').textContent, /since 1991-92$/);
  const one = await clubs('?team=BAR&season=1996');
  assert.match(one.body, /FIBA has no figures for Ramon Rivas, one of the club’s players, so the team figures are left out\./);
  assert.match(one.body, /FIBA’s statistics have no PIR, starters or coaches\./);
  assert.doesNotMatch(one.body, /coaches\.html|Unknown|games is not known/);
  assert.deepEqual(one.errors, []);
  assert.doesNotMatch((await clubs('?team=MUN')).body, /FIBA/);
});

test('a club of the nine alone says that FIBA names no coaches, and nothing on its page is broken', async () => {
  for (const code of ['GKI', 'TTK', 'SPL']) {
    const p = await clubs('?team=' + code);
    assert.match(p.body, /FIBA’s seasons name no coaches\./, code);
    assert.doesNotMatch(p.body, BROKEN, code);
    assert.deepEqual(p.errors, [], code);
  }
});

test('the all-time leaders of a club divide by the games that have the figure', async () => {
  const club = json('clubs/BAR.json');
  const who = { code: 'X', name: 'ONE, A', gp: 40, v: 100, f: 1995, l: 2001, have: { ast: 20 } };
  const p = await clubs('?team=BAR', { 'clubs/BAR.json': Object.assign({}, club, { leaders: Object.assign({}, club.leaders, { ast: [who] }) }) });
  assert.match(p.global.leadersTable('ast'), /<td><b>100<\/b><\/td><td>40<\/td><td>5\.0<\/td>/);
  assert.match(p.global.leadersTable('pir'), /FIBA’s games have no PIR\./);
  const [row] = C.rosterRows([{ code: 'X', name: 'X', gp: 4, have: { ast: 2 }, min: null, pts: 8, reb: 4, ast: 6, stl: 0, tov: 0, blk: null,
    pir: null, gs: null, fg2: null, fg3: null, ft: null }]);
  assert.deepEqual([row.pts, row.ast, row.blk], ['2.0', '3.0', '–']);
});

test('the arrows of 1999-00 and 2000-01 lead to each other, those of 2000s nowhere new', async () => {
  const to = (body, season) => new RegExp('class="cl-btn" href="seasons\\.html\\?season=' + season + '"').test(body);
  assert.ok(to((await seasons('?season=1999')).body, 2000));
  assert.ok(to((await seasons('?season=2000')).body, 1999));
  const supro = (await seasons('?season=2000s')).body;
  assert.doesNotMatch(supro, /Previous season/);       // as before FIBA's seasons
  assert.ok(to(supro, 2001));
});

test('the lists reach back to 1991-92', async () => {
  assert.match((await seasons('')).sub, /^Every EuroLeague season since 1991-92, and the 2000-01 SuproLeague$/);
  assert.match((await series('')).sub, /since 1991-92/);
  const list = await clubs('');
  assert.match(list.sub, /^Every EuroLeague club since 1991-92/);
  assert.match(list.body, /Numbers count from 1991-92/);
  assert.match(list.body, /Includes FIBA’s seasons, 1991-92 to 1999-2000\./);
});

test('a series page of the nine credits FIBA and states no home pattern', async () => {
  const id = Object.keys(json('series/1996.json').series).find(k => k.startsWith('qf'));
  const p = await series('?season=1996&id=' + id);
  const all = p.body + p.el('series-hero').innerHTML;
  assert.match(all, FIBA_LINK);
  assert.match(all, /Best-of-3/);
  assert.doesNotMatch(all, /home pattern/);
  assert.match((await series('?season=1996')).body, FIBA_LINK);
  assert.equal(SR.formatTxt({ format: 'best_of_3' }, true), 'Best-of-3');
});

test('the playoff series of a club season of the nine are told apart by their rounds', () => {
  const d = json('clubs/BAR/1996.json');
  const rows = C.seriesRows(1996, d.series, d.games);
  assert.deepEqual(rows.map(r => r.title), ['Round of 16', 'Quarterfinal', 'Semifinal', 'Final']);
  assert.deepEqual(rows.map(r => r.score.split('–')[0]), ['2', '2', String(d.games.filter(g => g.phase === 'FF')[0].pf), String(d.games.filter(g => g.phase === 'FF')[1].pf)]);
});

test('the titles on the Awards page carry the FIBA note', async () => {
  const p = await awards();
  assert.match(p.body + p.el('aw-panel').innerHTML, /titles since 1991-92[\s\S]*Includes FIBA’s seasons, 1991-92 to 1999-2000\./);
});

test('milestones say since the first season of their data, and a figure nobody has is a dash', () => {
  const deps = { short: n => n, surname: n => n, names: {}, logo: () => '', playerLink: (n, label) => label };
  const ms = [{ kind: 'reached', name: 'A, B', player_id: 'A', team: 'PAN', stat: 'gp', value: 100, step: 100, gap: 0 }];
  assert.match(H.renderHubHooks({ milestones: ms, since: 1991 }, null, deps), /since 1991-92/);
  assert.match(H.renderHubHooks({ milestones: ms }, null, deps), /since 2000-01/);
  const game = { year: 1996, season: 1995, gamecode: 1, name: 'A', player_id: 'A', team: 'PAN', opp: 'TEL', team_pts: 80, opp_pts: 70, pts: 20, reb: null, ast: null, pir: null };
  const html = H.renderHubHooks({}, { month: 4, day: 11, birthdays: [], games: [game] }, deps);
  assert.doesNotMatch(html, BROKEN);
  assert.match(html, /–/);
});
