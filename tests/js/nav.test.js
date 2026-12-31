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
  assert.equal(links.length, 42);
  for (const l of links) assert.ok(l.text && l.desc && l.words, l.href);
  const players = nav.NAV_GROUPS.find(g => g.label === 'Players').links.map(l => l.href);
  assert.equal(players[players.indexOf('compare.html') + 1], 'scouting.html');
  assert.equal(players[players.indexOf('scouting.html') + 1], 'projections.html');
  assert.ok(nav.NAV_GROUPS.find(g => g.label === 'Teams').links.some(l => l.href === 'coaches.html' && l.text === 'Coaches'));
  assert.equal(nav.NAV_GROUPS.find(g => g.label === 'Teams').links[1].href, 'clubs.html');
  const teams = nav.NAV_GROUPS.find(g => g.label === 'Teams').links.map(l => l.href);
  assert.equal(teams[teams.indexOf('coaches.html') + 1], 'transfers.html');
  assert.equal(teams[teams.indexOf('pace.html') + 1], 'possession-starts.html');
  assert.equal(teams[teams.indexOf('possession-starts.html') + 1], 'the-bonus.html');
  assert.equal(teams.at(-1), 'home-court.html');
  assert.deepEqual(players.slice(-3), ['shotquality.html', 'fouls-drawn.html', 'how-players-age.html']);
  const history = nav.NAV_GROUPS.find(g => g.label === 'History').links;
  assert.deepEqual(history.slice(0, 3).map(l => l.text), ['Seasons', 'All-Time Records', 'Awards']);
  const season = nav.NAV_GROUPS.find(g => g.label === 'Season').links;
  assert.deepEqual([season.at(-1).href, season.at(-1).text], ['how-the-game-changed.html', 'How the Game Changed']);
  assert.equal(nav.NAV_ABOUT.href, 'about.html');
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
  assert.ok(r.find(x => x.label === 'Tyrique Jones').detail.startsWith('OLY / PAR'));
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
  assert.deepEqual(r, { type: 'coach', href: 'coaches.html?code=WBC', label: 'Zeljko Obradovic', detail: 'Coach · 3 teams · 2007–2026' });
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

test('search finds pages by name and by what people call them', () => {
  const first = q => nav.search(INDEX, q)[0];
  for (const [q, href] of [['standings', 'index.html'], ['records', 'records.html'], ['mvp', 'mvp.html'], ['shot quality', 'shotquality.html'],
    ['Is it real', 'starts.html'], ['transfers', 'transfers.html'], ['compare', 'compare.html'], ['gci', 'game-control.html'], ['shots', 'shots.html'], ['playoff odds', 'index.html'],
    ['playoffs', 'playoffs.html'], ['team stats', 'team.html'], ['onoff', 'onoff.html'], ['trades', 'transfers.html'], ['about', 'about.html']]) {
    assert.deepEqual([first(q).type, first(q).href, first(q).detail], ['page', href, 'Page'], q);
  }
});

test('someone with exactly that surname comes before a page found by it', () => {
  const index = { ...INDEX, players: [P('1', 'BEST, TRAVIS', 'OLY', 2004, 2008, 1), P('2', 'BESTOV, A', 'OLY', 2020, 2026, 3)] };
  assert.deepEqual(nav.search(index, 'best').slice(0, 2).map(r => r.type), ['player', 'page']);
});

test('a page never pushes a player down unless its name was typed in full', () => {
  const index = { ...INDEX, players: [P('1', 'SHOTTON, A', 'OLY', 2020, 2026, 3)] };
  assert.equal(nav.search(index, 'shot')[0].type, 'page');
  assert.equal(nav.search(index, 'sho')[0].type, 'player');
  assert.equal(nav.search(index, 'shott')[0].type, 'player');
});

test('clubs are found by their nicknames and named in full in the details', () => {
  globalThis.TEAM_NAMES = { BAR: 'Barcelona', RED: 'Crvena Zvezda', OLY: 'Olympiacos', PAR: 'Partizan' };
  try {
    const index = { ...INDEX, coaches: COACHES, teams: INDEX.teams.concat([{ c: 'RED', n: 'CRVENA ZVEZDA' }]) };
    assert.equal(nav.search(index, 'barca')[0].href, 'team.html?team=BAR');
    assert.equal(nav.search(index, 'Barça')[0].href, 'team.html?team=BAR');
    assert.equal(nav.search(index, 'red star')[0].href, 'team.html?team=RED');
    assert.equal(nav.search(index, 'vezenkov')[0].detail, 'Olympiacos · 2015–2026');
    assert.equal(nav.search(index, 'tyrique')[0].detail, 'Olympiacos / Partizan · 2023–2026');
  } finally { delete globalThis.TEAM_NAMES; }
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

/* ── Clubs ────────────────────────────────────────────────────── */

const CLUBS = [
  { c: 'OLY', f: 2007, l: 2026, a: true }, { c: 'SIE', f: 2007, l: 2013, a: false }, { c: 'BIL', f: 2011, l: 2011, a: false },
  { c: 'DYR', f: 2019, l: 2021, a: false }, { c: 'CTU', f: 2011, l: 2012, a: false }, { c: 'NEW', f: 2020, l: 2020, a: false },
];
function withClubs(fn) {
  globalThis.TEAM_NAMES = { OLY: 'Olympiacos', SIE: 'Montepaschi Siena', BIL: 'Bilbao Basket', DYR: 'Zenit St Petersburg', CTU: 'Cantù' };
  try { fn({ ...INDEX, clubs: CLUBS }); } finally { delete globalThis.TEAM_NAMES; }
}

test('search finds a club of earlier seasons by name or code, with its years', () => withClubs(index => {
  assert.deepEqual(nav.search(index, 'siena'), [{ type: 'club', href: 'clubs.html?team=SIE', label: 'Montepaschi Siena', detail: 'Club · 2007–2013' }]);
  assert.equal(nav.search(index, 'bilbao')[0].detail, 'Club · 2011');
  for (const q of ['SIENA monte', 'siéna', 'sie']) assert.equal(nav.search(index, q)[0].href, 'clubs.html?team=SIE', q);
  assert.equal(nav.search(index, 'petersburg zenit')[0].href, 'clubs.html?team=DYR');
  for (const q of ['cantu', 'Cantù']) assert.equal(nav.search(index, q)[0].label, 'Cantù', q);
  assert.equal(nav.search(index, 'new')[0].label, 'NEW');   // a club without a name yet
}));

test('a current team is listed once and opens the Team page', () => withClubs(index => {
  assert.deepEqual(nav.search(index, 'olympiacos').map(r => r.href), ['team.html?team=OLY']);
  const gone = { ...index, teams: index.teams.filter(t => t.c !== 'OLY') };
  assert.deepEqual(nav.search(gone, 'olympiacos').map(r => r.href), ['clubs.html?team=OLY']);
}));

/* One name for a current team, a former club, a player and a coach. */
const SHARED = {
  season: 2026,
  teams: [{ c: 'BAR', n: 'FC BARCELONA' }],
  clubs: [{ c: 'BAR', f: 2007, l: 2026 }, { c: 'BRS', f: 2008, l: 2009 }, { c: 'BAC', f: 2010, l: 2010 }],
  players: [P('1', 'BARCROFT, WILL', 'BAR', 2020, 2026, 5), P('2', 'BACON, OLD', 'BAR', 2008, 2009, 2)],
  coaches: [{ c: 'C1', n: 'Aldo Barcaro', t: ['BAR'], f: 2010, l: 2012, gp: 40, a: false }],
};
function withShared(fn) {
  globalThis.TEAM_NAMES = { BAR: 'Barcelona', BRS: 'Barcino Basket', BAC: 'Bacau' };
  try { fn(q => nav.search(SHARED, q).filter(r => r.type !== 'page').map(r => r.href.replace(/^.*=/, ''))); } finally { delete globalThis.TEAM_NAMES; }
}

test('from four letters on, former clubs come right after the current teams', () => withShared(found => {
  for (const q of ['barc', 'BÀRC']) assert.deepEqual(found(q), ['BAR', 'BRS', '1', 'C1'], q);
}));

test('in shorter searches former clubs come after the players and coaches', () => withShared(found => {
  assert.deepEqual(found('bar'), ['BAR', '1', 'C1', 'BRS']);
  assert.deepEqual(found('b'), ['BAR', '1', '2', 'C1', 'BRS', 'BAC']);
}));

test('a former club\'s exact code finds it before the people, only that club', () => withShared(found => {
  assert.deepEqual(found('bac'), ['BAC', '2']);
  assert.deepEqual(found('BRS'), ['BRS']);
  assert.deepEqual(found('ba'), ['BAR', '1', '2', 'C1', 'BRS', 'BAC']);
}));

test('former clubs do not push players out of a short search', () => withClubs(index => {
  const clubs = ['Cantù', 'Charleroi', 'Cibona', 'Cholet', 'Caja Laboral', 'Chalon'].map((n, i) => ({ c: 'X' + i, n, f: 2010, l: 2011 }));
  clubs.forEach(c => { TEAM_NAMES[c.c] = c.n; });
  const players = ['CLYBURN, WILL', 'CAMPAZZO, FACUNDO', 'CORDINIER, ISAIA', 'CALATHES, NICK'].map((n, i) => P('7' + i, n, 'OLY', 2015, 2026, 9 - i));
  const r = nav.search({ ...index, clubs, players }, 'c');
  assert.deepEqual(r.map(x => x.type), ['player', 'player', 'player', 'player', 'club', 'club', 'club', 'club']);
}));

test('former clubs are found by their names', () => {
  globalThis.TEAM_NAMES = { SIE: 'Montepaschi Siena', UNK: 'UNICS Kazan', MAR: 'Maroussi' };
  try {
    const index = { season: 2026, teams: [], coaches: [], clubs: ['SIE', 'UNK', 'MAR'].map(c => ({ c, f: 2009, l: 2010 })), players: [P('1', 'MARINKOVIC, VANJA', 'BAR', 2017, 2026, 8), P('2', 'MAROUSIS, A', 'BAR', 2017, 2026, 8)] };
    for (const [q, code] of [['siena', 'SIE'], ['kazan', 'UNK'], ['maroussi', 'MAR'], ['maro', 'MAR'], ['mar', 'MAR']]) {
      assert.equal(nav.search(index, q)[0].href, 'clubs.html?team=' + code, q);
    }
    assert.equal(nav.search(index, 'ma').filter(r => r.type !== 'page').at(-1).href, 'clubs.html?team=MAR');
  } finally { delete globalThis.TEAM_NAMES; }
});

test('search works when the club index or the team names did not load', () => {
  assert.equal(nav.search({ ...INDEX, clubs: null }, 'vez').length, 1);
  assert.deepEqual(nav.search({ ...INDEX, clubs: null }, 'oly').map(r => r.type)[0], 'team');
  assert.equal(nav.search({ ...INDEX, clubs: CLUBS }, 'sie')[0].href, 'clubs.html?team=SIE');
});
