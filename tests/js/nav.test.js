const test = require('node:test');
const assert = require('node:assert/strict');
const nav = require('../../docs/nav.js');
const realNames = require('../../docs/names.js');
globalThis.PlayerNames = realNames; // pages load names.js before nav.js

const P = (c, n, t, f, l, s) => ({ c, n, t, f, l, s });
const INDEX = {
  season: 2026,
  players: [
    P('003469', 'VEZENKOV, SASHA', 'OLY', 2015, 2026, 10),
    P('000001', "BRISSETT, O'SHAE J", 'BAR', 2020, 2026, 4),
    P('000002', 'HAYES-DAVIS, NIGEL', 'MIL', 2018, 2026, 5),
    P('000003', 'DONČIĆ, LUKA', 'RMB', 2018, 2018, 1),
    P('000004', 'CLARK III, JIMMY', 'BAR', 2024, 2026, 2),
    P('000005', 'BACOT JR., ARMANDO', 'OLY', 2025, 2026, 1),
    P('000006', 'JONES, TYRIQUE', 'OLY/PAR', 2023, 2026, 3),
    P('000007', 'JONES, CARLIK', 'MIL', 2024, 2026, 6),
    P('000008', 'JONES, OLD', 'BAR', 2010, 2012, 2),
  ],
  teams: [
    { c: 'OLY', n: 'OLYMPIACOS PIRAEUS' },
    { c: 'BAR', n: 'FC BARCELONA' },
    { c: 'MIL', n: 'EA7 EMPORIO ARMANI MILAN' },
  ],
};

test('currentPage', () => {
  assert.equal(nav.currentPage('/euroleague-analytics/'), 'index.html');
  assert.equal(nav.currentPage('/euroleague-analytics/team.html'), 'team.html');
  assert.equal(nav.currentPage('/series.html'), 'series.html');
  assert.equal(nav.currentPage('/'), 'index.html');
  assert.equal(nav.currentPage('/euroleague-analytics/team'), 'team.html');
});

test('NAV_GROUPS', () => {
  assert.deepEqual(nav.NAV_GROUPS.map(g => g.label), ['Season', 'Teams', 'Players', 'History']);
  const links = nav.NAV_GROUPS.flatMap(g => g.links);
  assert.equal(links.length, 27);
  assert.ok(nav.NAV_GROUPS.find(g => g.label === 'Teams').links.some(l => l.href === 'coaches.html' && l.text === 'Coaches'));
  assert.deepEqual(nav.NAV_GROUPS.find(g => g.label === 'Teams').links[1], { href: 'clubs.html', text: 'Clubs' });
  const history = nav.NAV_GROUPS.find(g => g.label === 'History').links;
  assert.deepEqual(history.slice(0, 2), [{ href: 'records.html', text: 'All-Time Records' }, { href: 'series.html', text: 'Playoff Series' }]);
  assert.deepEqual(nav.NAV_ABOUT, { href: 'about.html', text: 'About' });
});

test('formatTeamName', () => {
  assert.equal(nav.formatTeamName('FC BARCELONA'), 'FC Barcelona');
  assert.equal(nav.formatTeamName('EA7 EMPORIO ARMANI MILAN'), 'EA7 Emporio Armani Milan');
  assert.equal(nav.formatTeamName('OLYMPIACOS PIRAEUS'), 'Olympiacos Piraeus');
  assert.equal(nav.formatTeamName('KOSNER BASKONIA VITORIA-GASTEIZ'), 'Kosner Baskonia Vitoria-Gasteiz');
  assert.equal(nav.formatTeamName('LDLC ASVEL VILLEURBANNE'), 'LDLC ASVEL Villeurbanne');
  assert.equal(nav.formatTeamName('HAPOEL IBI TEL AVIV'), 'Hapoel IBI Tel Aviv');
});

test('search labels fall back to the raw name without PlayerNames', () => {
  delete globalThis.PlayerNames;
  try {
    assert.equal(nav.search(INDEX, 'vezenkov')[0].label, 'VEZENKOV, SASHA');
  } finally { globalThis.PlayerNames = realNames; }
  assert.equal(nav.search(INDEX, 'vezenkov')[0].label, 'Sasha Vezenkov');
});

test('search matching', () => {
  for (const q of ['vez', 'sasha vez', 'vez sasha']) {
    assert.equal(nav.search(INDEX, q)[0].href, 'player.html?code=003469', q);
  }
  assert.ok(nav.search(INDEX, 'doncic').some(r => r.label === 'Luka Dončić'));
  assert.ok(nav.search(INDEX, "o'shae").some(r => r.href === 'player.html?code=000001'));
  assert.ok(nav.search(INDEX, 'oshae').some(r => r.href === 'player.html?code=000001'));
  assert.ok(nav.search(INDEX, 'davis').some(r => r.href === 'player.html?code=000002'));
  assert.deepEqual(nav.search(INDEX, ''), []);
  assert.deepEqual(nav.search(INDEX, 'zzz'), []);
});

test('search teams', () => {
  const r = nav.search(INDEX, 'oly');
  assert.equal(r[0].type, 'team');
  assert.equal(r[0].href, 'team.html?team=OLY');
  assert.equal(r[0].label, 'Olympiacos Piraeus');
  assert.equal(r[0].detail, 'Team');
  assert.ok(!r.some(x => x.href.includes(';')));
});

test('search ranking and detail', () => {
  const r = nav.search(INDEX, 'jones');
  const labels = r.map(x => x.label);
  assert.ok(labels.indexOf('Carlik Jones') < labels.indexOf('Old Jones'));
  assert.ok(r.find(x => x.label === 'Tyrique Jones').detail.startsWith('OLY/PAR'));
  assert.equal(r.find(x => x.label === 'Old Jones').detail, 'BAR · 2010–2012');
  assert.equal(nav.search(INDEX, 'doncic')[0].detail, 'RMB · 2018');
});

const COACHES = [
  { c: 'WBC', n: 'Zeljko Obradovic', t: ['PAN', 'ULK', 'PAR'], f: 2007, l: 2026, gp: 380, a: true },
  { c: 'JUO', n: 'Vassilis Spanoulis', t: ['MCO'], f: 2024, l: 2024, gp: 30, a: false },
  { c: '001869', n: 'Georgios Bartzokas', t: ['MAR', 'TIV', 'BAR', 'OLY'], f: 2009, l: 2026, gp: 380, a: true },
];

test('search finds coaches by any part of the name, with link and detail', () => {
  const index = { ...INDEX, coaches: COACHES };
  const [r] = nav.search(index, 'obradovic zel');
  assert.deepEqual(r, { type: 'coach', href: 'coaches.html?code=WBC', label: 'Zeljko Obradovic', detail: 'Coach · PAN/ULK/PAR · 2007–2026' });
  assert.equal(nav.search(index, 'bartz')[0].detail, 'Coach · 4 teams · 2009–2026');
  assert.equal(nav.search(index, 'spanoulis')[0].detail, 'Coach · MCO · 2024');
});

test('a coach who also played is listed under both, the player first', () => {
  const index = { ...INDEX, coaches: COACHES, players: INDEX.players.concat([P('JUO', 'SPANOULIS, VASSILIS', 'OLY', 2007, 2020, 14)]) };
  assert.deepEqual(nav.search(index, 'spanoulis').map(r => r.href), ['player.html?code=JUO', 'coaches.html?code=JUO']);
});

test('search works when the coach index did not load', () => {
  assert.equal(nav.search({ ...INDEX, coaches: null }, 'vez').length, 1);
  assert.deepEqual(nav.search(INDEX, 'obradovic'), []);
});

test('search limit', () => {
  const players = Array.from({ length: 12 }, (_, i) => P('9' + i, 'SMITH, P' + i, 'OLY', 2020, 2026, i));
  assert.equal(nav.search({ season: 2026, players, teams: [] }, 'smith').length, 8);
});

test('defines no browser globals', () => {
  const vm = require('node:vm');
  const fs = require('node:fs');
  const sandbox = {};
  vm.runInNewContext(fs.readFileSync(require.resolve('../../docs/nav.js'), 'utf8'), sandbox);
  assert.deepEqual(Object.keys(sandbox), []);
});

test('normalizeText folds letters NFD cannot decompose', () => {
  assert.equal(nav.normalizeText('Đorđević'), 'djordjevic');
  assert.deepEqual(nav.tokens('Łukasz'), ['lukasz']);
  assert.equal(nav.normalizeText('Weiß Ørn Iı'), 'weiss orn ii');
});
