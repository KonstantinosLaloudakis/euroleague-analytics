/* The Careers page's link to the Scouting Report (page-harness.js): only for a listed player, and the page reads the same
   without the index. The career and the index are made up. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open: openPage } = require('./page-harness.js');

const season = { season: '2040-41', team_code: 'OLY', team_name: 'Olympiacos', ppg: 10, rpg: 2, apg: 3, pir: 11, games: 12 };
const career = code => ({ code, name: 'DOE, JOHN', seasons: [season], career: {} });
const FILES = { 'careers/T1.json': career('T1'), 'careers/T2.json': career('T2'), 'scouting/index.json': { players: [{ c: 'T1' }] } };
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };

async function open(search, files = {}, extra) {
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, search, Object.assign({}, FILES, files), extra);
  await settle();
  return p;
}
const link = p => p.el('hero-scouting');

test('a listed player gets one link to his scouting report', async () => {
  const p = await open('?code=T1');
  assert.equal(p.body.split('What would he bring to another club?').length - 1, 1);
  assert.equal(link(p).href, 'scouting.html?player=T1');
  assert.equal(link(p).hidden, false);
  assert.equal(p.asked.filter(f => f === 'scouting/index.json').length, 1);
  assert.ok(p.asked.indexOf('scouting/index.json') > p.asked.indexOf('careers/T1.json'));
});

test('a player who is not listed gets none', async () => {
  const p = await open('?code=T2');
  assert.equal(link(p).hidden, true);
  assert.equal(link(p).href, undefined);
});

test('without the index, or with a broken one, the page reads the same', async () => {
  const none = await open('?code=T2');
  for (const index of [null, {}]) {
    const p = await open('?code=T1', { 'scouting/index.json': index });
    assert.equal(link(p).hidden, true);
    assert.equal(p.body.replaceAll('T1', 'T2'), none.body);
    assert.deepEqual(p.errors, []);
  }
});

test('the welcome page does not ask for the index', async () => {
  const p = await open('');
  assert.ok(!p.asked.includes('scouting/index.json'));
});
