const test = require('node:test');
const assert = require('node:assert');
const { pickDay, milestoneText, streakText, renderHubHooks } = require('../../docs/hub-hooks.js');

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const deps = {
  names: { OLY: 'Olympiacos', PAR: 'Partizan', IST: 'Anadolu Efes' },
  short: n => 'S. ' + n.split(', ')[0],
  surname: n => n.split(', ')[0].charAt(0) + n.split(', ')[0].slice(1).toLowerCase(),
  // like PlayerLinks.link: escapes the label itself
  logo: (c, size) => '<img class="logo" data-c="' + esc(c) + '" data-s="' + size + '">',
  playerLink: (n, label, ids) => '<a href="player.html?code=' + ids.code + '">' + esc(label) + '</a>',
};

const game = (year, pir, extra) => Object.assign({ year, season: year, gamecode: 7, player_id: '1', name: 'MARIC, ALEKSANDAR',
  team: 'PAR', opp: 'IST', pts: 34, reb: 16, ast: 1, pir }, extra);

test('pickDay drops current-year games, keeps 3, computes ages', () => {
  const otd = { '12-10': {
    games: [game(2026, 60), game(2009, 49), game(2010, 40), game(2011, 39), game(2012, 38)],
    birthdays: [{ player_id: '2', name: 'NOVI, MICHELE', year: 1988 }],
  } };
  const d = pickDay(otd, new Date(2026, 11, 10));
  assert.deepStrictEqual(d.games.map(g => g.year), [2009, 2010, 2011]);
  assert.strictEqual(d.birthdays[0].age, 38);
  assert.strictEqual(d.month, 12);
  assert.strictEqual(d.day, 10);
});

test('pickDay sorts kept candidates by PIR then points after dropping current year', () => {
  const otd = { '12-10': { games: [
    game(2026, 90), game(2009, 30, { pts: 10 }), game(2010, 50), game(2011, 30, { pts: 20 }), game(2012, 40), game(2013, 20),
  ], birthdays: [] } };
  const d = pickDay(otd, new Date(2026, 11, 10));
  assert.deepStrictEqual(d.games.map(g => g.year), [2010, 2012, 2011]);
});

test('heading escapes the round', () => {
  const html = renderHubHooks({ phase: 'RS', round: '<b>', milestones: [{ kind: 'reached', stat: 'pts', value: 1000, gap: 0, name: 'A, B', team: 'X', player_id: '1' }], streaks: [] }, null, deps);
  assert.ok(html.includes('Round &lt;b&gt; '));
});

test('pickDay leap day and missing key', () => {
  const otd = { '02-29': { games: [game(2012, 30)], birthdays: [] } };
  assert.strictEqual(pickDay(otd, new Date(2028, 1, 29)).games.length, 1);
  const d = pickDay(otd, new Date(2027, 2, 1));
  assert.deepStrictEqual([d.games, d.birthdays], [[], []]);
  assert.deepStrictEqual(pickDay(null, new Date(2027, 2, 1)).games, []);
});

test('milestoneText copy', () => {
  const m = (kind, stat, value, gap) => milestoneText({ kind, stat, value, gap });
  assert.strictEqual(m('reached', 'ast', 500, 0), '500 assists');
  assert.strictEqual(m('reached', 'pts', 1000, 0), '1,000 points');
  assert.strictEqual(m('reached', 'reb', 2500, 0), '2,500 rebounds');
  assert.strictEqual(m('upcoming', 'pts', 4000, 12), '12 from 4,000 points');
  assert.strictEqual(m('upcoming', 'fg3m', 500, 1), '1 from 500 threes');
  assert.strictEqual(m('upcoming', 'gp', 200, 1), '1 from 200 games');
});

test('streakText copy', () => {
  const s = (type, length, all) => streakText({ type, length, all_season: !!all });
  assert.strictEqual(s('pts20', 3), '3 straight 20-point games');
  assert.strictEqual(s('pts10', 12), '12 straight double-digit games');
  assert.strictEqual(s('three', 9), '9 straight games with a three');
  assert.strictEqual(s('pir15', 11), '11 straight 15+ PIR games');
  assert.strictEqual(s('dd', 4), '4 straight double-doubles');
  assert.strictEqual(s('pts20', 3, true), '20+ points in all 3 games');
  assert.strictEqual(s('pts10', 12, true), 'double figures in all 12 games');
  assert.strictEqual(s('three', 15, true), 'a three in all 15 games');
  assert.strictEqual(s('pir15', 11, true), '15+ PIR in all 11 games');
  assert.strictEqual(s('dd', 3, true), 'a double-double in all 3 games');
});

const hooks = {
  phase: 'RS', round: 15,
  milestones: [
    { kind: 'reached', player_id: '12', name: 'WRIGHT, MOSES', team: 'MIL', stat: 'pts', value: 1000, gap: 0, step: 1000 },
    { kind: 'upcoming', player_id: '34', name: 'VEZENKOV, SASHA', team: 'OLY', stat: 'pts', value: 4000, gap: 12, step: 1000 },
  ],
  streaks: [{ player_id: '34', name: 'VEZENKOV, SASHA', team: 'OLY', type: 'pir15', length: 11, all_season: false }],
};
const day = { month: 12, day: 10, games: [game(2009, 49)], birthdays: [] };

test('renderHubHooks full render', () => {
  const html = renderHubHooks(hooks, day, deps);
  assert.ok(html.includes('Round 15 · Milestones, streaks and history'));
  assert.ok(html.includes('Reached') && html.includes('Coming up') && html.includes('Hot streaks'));
  assert.ok(html.includes('1,000 points') && html.includes('12 from 4,000 points'));
  assert.ok(html.includes('11 straight 15+ PIR games'));
  assert.ok(html.includes('On this day · 10 Dec'));
  assert.ok(html.includes('<span class="hub-hook-year">2009</span>') && html.includes('34 pts 16 reb 1 ast</strong> · '));
  assert.ok(html.includes('>Partizan vs Anadolu Efes</a>'));
  assert.ok(html.includes('replay.html?season=2009&amp;game=7'));
  assert.ok(html.includes('EuroLeague Analytics · since 2000-01'));
});

test('phase headings', () => {
  const h = p => renderHubHooks(Object.assign({}, hooks, { phase: p }), day, deps);
  assert.ok(h('PI').includes('Play-in · Milestones, streaks and history'));
  assert.ok(h('PO').includes('Playoffs · Milestones'));
  assert.ok(h('FF').includes('Final Four · Milestones'));
  assert.ok(h('TS').includes('Top 16 · Milestones'));
});

test('only On this day card when hooks are empty; empty everything gives empty string', () => {
  const empty = { phase: 'RS', round: 1, milestones: [], streaks: [] };
  const html = renderHubHooks(empty, day, deps);
  assert.ok(html.includes('On this day'));
  assert.ok(!html.includes('Milestones</h3>') && !html.includes('Hot streaks'));
  assert.strictEqual(renderHubHooks(empty, { month: 1, day: 1, games: [], birthdays: [] }, deps), '');
  assert.strictEqual(renderHubHooks({ phase: null, round: null, milestones: [], streaks: [] }, null, deps), '');
});

test('untrusted text is escaped', () => {
  const h = { phase: 'RS', round: 2,
    milestones: [{ kind: 'reached', player_id: '1', name: "O'NEALE, ROYCE", team: '<b>', stat: 'pts', value: 1000, gap: 0 }],
    streaks: [{ player_id: '1', name: "O'NEALE, ROYCE", team: '<b>', type: 'dd', length: 3, all_season: false }] };
  const html = renderHubHooks(h, { month: 1, day: 1, games: [game(2009, 5, { team: '<b>', opp: '<i>' })], birthdays: [] }, deps);
  assert.ok(!html.includes('<b>') && !html.includes('<i>'));
  assert.ok(html.includes('&lt;b&gt;'));
  assert.ok(html.includes('O&#39;NEALE'));
  assert.ok(!html.includes("O'NEALE"));
});

test('birthdays: 7 names show 5 plus and 2 more', () => {
  const bds = [];
  for (let i = 0; i < 7; i++) bds.push({ player_id: String(i), name: 'NAME' + i + ', X', age: 38 - i, year: 1988 + i });
  const html = renderHubHooks({ phase: null, milestones: [], streaks: [] },
    { month: 3, day: 5, games: [], birthdays: bds }, deps);
  assert.ok(html.includes('Birthdays: '));
  assert.ok(html.includes('Name0</a> (38)'));
  assert.ok(html.includes('Name4</a> (34)'));
  assert.ok(!html.includes('Name5'));
  assert.ok(html.includes('and 2 more'));
  assert.ok(html.indexOf('Name0') < html.indexOf('Name4'));
});

test('unknown streak type does not take a slot', () => {
  const ss = [];
  for (let i = 0; i < 6; i++) ss.push({ player_id: String(i), name: 'P' + i + ', X', team: 'OLY', type: i === 0 ? 'bogus' : 'dd', length: 3, all_season: false });
  const html = renderHubHooks({ phase: 'RS', round: 3, milestones: [], streaks: ss }, null, deps);
  assert.strictEqual((html.match(/<li>/g) || []).length, 5);
});

test('birthday-only day with no hooks renders just On this day', () => {
  const d = { month: 3, day: 5, games: [], birthdays: [{ player_id: '1', name: 'NOVI, MICHELE', age: 38 }] };
  for (const h of [null, undefined]) {
    const html = renderHubHooks(h, d, deps);
    assert.ok(html.includes('On this day · 5 Mar') && html.includes('Birthdays: '));
    assert.ok(!html.includes('Hot streaks') && !html.includes('>Milestones<'));
  }
});

test('heading when phase is null', () => {
  const html = renderHubHooks({ phase: null, milestones: [], streaks: [] }, day, deps);
  assert.ok(html.includes('<h2>Milestones, streaks and history</h2>'));
  assert.ok(!html.includes('Round '));
});

const ms = (extra) => renderHubHooks({ phase: 'RS', round: 1, streaks: [], milestones: [Object.assign(
  { kind: 'upcoming', player_id: '34', name: 'VEZENKOV, SASHA', team: 'OLY', stat: 'pts', value: 4000, gap: 12, step: 1000 }, extra)] }, null, deps);

test('achievement text is wrapped in the bold accent element', () => {
  const html = renderHubHooks(hooks, null, deps);
  assert.ok(html.includes('<strong class="hub-hook-ach">1,000 points</strong>'));
  assert.ok(html.includes('<strong class="hub-hook-ach">12 from 4,000 points</strong>'));
  assert.ok(html.includes('<strong class="hub-hook-ach">11 straight 15+ PIR games</strong>'));
});

test('team logo replaces the team code text', () => {
  const html = renderHubHooks(hooks, null, deps);
  assert.ok(html.includes('data-c="OLY" data-s="18"') && html.includes('data-c="MIL" data-s="18"'));
  assert.ok(!html.includes('hub-hook-team'));
});

test('upcoming milestones show a muted running count', () => {
  assert.ok(ms().includes('<span class="hub-hook-count">3,988 / 4,000</span>'));
  assert.ok(ms({ stat: 'gp', value: 200, gap: 1, step: 100 }).includes('199 / 200'));
  assert.ok(!ms({ gap: undefined }).includes('hub-hook-count'));
  assert.ok(!ms({ value: 'x' }).includes('hub-hook-count'));
});

test('no progress bar anywhere; reached lines have no count', () => {
  const html = renderHubHooks(hooks, null, deps);
  assert.ok(!html.includes('progressbar'));
  assert.ok(!html.split('Coming up')[0].includes('hub-hook-count'));
});

test('On this day score line with en dash, and fallback', () => {
  const withScore = renderHubHooks({ phase: null, milestones: [], streaks: [] },
    { month: 12, day: 10, games: [game(2009, 49, { team_pts: 98, opp_pts: 89 })], birthdays: [] }, deps);
  assert.ok(withScore.includes('Partizan <span class="hub-hook-score">98\u201389</span> Anadolu Efes</a>'));
  const missing = renderHubHooks({ phase: null, milestones: [], streaks: [] },
    { month: 12, day: 10, games: [game(2009, 49, { team_pts: null, opp_pts: 89 })], birthdays: [] }, deps);
  assert.ok(missing.includes('>Partizan vs Anadolu Efes</a>'));
});

test('On this day falls back to the code when a name is missing', () => {
  const html = renderHubHooks({ phase: null, milestones: [], streaks: [] },
    { month: 12, day: 10, games: [game(2009, 49, { team: 'ZZZ', team_pts: 1, opp_pts: 2 })], birthdays: [] }, deps);
  assert.ok(html.includes('>ZZZ <span class="hub-hook-score">1\u20132</span> Anadolu Efes</a>'));
});

test('the Hot streaks card links to all active 10+ point streaks', () => {
  const link = 'finder.html?mode=streaks&amp;active=1&amp;c=pts:ge:10';
  const html = renderHubHooks(hooks, null, deps);
  assert.ok(html.includes('href="' + link + '">All active 10+ point streaks</a>'));
  assert.strictEqual(html.split(link).length, 2);
  assert.ok(!renderHubHooks(Object.assign({}, hooks, { streaks: [] }), day, deps).includes(link));
});

test('On this day: no Replay link before there is play-by-play, the score stays', () => {
  const card = season => renderHubHooks({ milestones: [], streaks: [] },
    { month: 1, day: 5, games: [game(season + 1, 40, { season, team_pts: 90, opp_pts: 80 })], birthdays: [] }, deps);
  const old = card(2006);
  assert.ok(!old.includes('replay.html'), old);
  assert.ok(old.includes('Partizan <span class="hub-hook-score">90\u201380</span> Anadolu Efes'), old);
  assert.ok(card(2007).includes('replay.html?season=2007&amp;game=7'));
});
