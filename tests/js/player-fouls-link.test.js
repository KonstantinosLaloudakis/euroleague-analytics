/* The Careers page's line on fouls drawn (page-harness.js): only for a player of career.json, and the page reads the same
   without the file. The career and the file are made up. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');
const C = require('../../docs/fouls-drawn-core.js');

const FILE = 'fouls_drawn/career.json';
const season = { season: '2040-41', team_code: 'OLY', team_name: 'Olympiacos', ppg: 10, rpg: 2, apg: 3, pir: 11, games: 12 };
const career = code => ({ code, name: 'DOE, JOHN', seasons: [season], career: {} });
const FILES = { 'careers/T1.json': career('T1'), 'careers/T2.json': career('T2'),
  [FILE]: { min: 2000, players: [{ c: 'T1', n: 'DOE, JOHN', fd: 410, m: 2000 }] } };
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };

async function open(search, files = {}) {
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, search, Object.assign({}, FILES, files));
  await settle();
  return p;
}
const link = p => p.el('hero-fouls');

test('a player of career.json gets his figure, with a link to his row', async () => {
  const p = await open('?code=T1');
  assert.equal(link(p).textContent, 'Fouled 8.2 times per 40 minutes, career');
  assert.equal(link(p).href, 'fouls-drawn.html?season=career&q=John%20Doe');
  assert.equal(link(p).hidden, false);
});

test('the link searches for the name the Fouls Drawn file has, not the careers file\u2019s', async () => {
  const p = await open('?code=T1', { [FILE]: { min: 2000, players: [{ c: 'T1', n: 'DOE, J.R.', fd: 410, m: 2000 }] } });
  assert.equal(link(p).href, 'fouls-drawn.html?season=career&q=J.R.%20Doe');
});

test('over every career of the real file, the link\u2019s search finds that player', () => {
  const file = json('fouls_drawn/career.json'), rows = C.listRows(file);
  const lost = file.players.filter(p => {
    const q = C.parseParams(C.careerHref(p).split('.html')[1], { seasons: [2025], all: [2025] }).q;
    return !C.findPlayers(rows, q).some(r => r.code === p.c);
  });
  assert.deepEqual(lost.map(p => p.n), []);
});

test('a player who is not in it gets none', async () => {
  const p = await open('?code=T2');
  assert.equal(link(p).hidden, true);
  assert.equal(link(p).href, undefined);
});

test('without the file, or with a broken one, the page reads the same', async () => {
  for (const file of [null, {}]) {
    const p = await open('?code=T1', { [FILE]: file });
    assert.equal(link(p).hidden, true);
    assert.deepEqual(p.errors, []);
  }
});
