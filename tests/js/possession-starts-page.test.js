/* The How Possessions Start page as a whole (page-harness.js): the real files for a smoke test, made-up ones for everything
   that would change with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const INDEX = 'possession_starts/index.json';
const STARTS = ['steal', 'turnover', 'rebound', 'score', 'timeout', 'other'];
const by = list => Object.fromEntries(STARTS.map((k, i) => [k, list[i]]));
const league = (pts, timed) => by([100, 100, 300, 400, 50, 50].map((n, i) => ({ n, pts: pts[i], sec: timed === false || i === 5 ? null : 10 + i, x: 1.05 })));
const teamBlock = margin => ({ g: 2, off: by([[40, 60], [30, 30], [80, 90], [90, 99], [5, 9], [10, 10]]), def: by([[30, 33], [30, 30], [80, 80], [90, 90], [25, 25], [10, 10]]), margin: by(margin) });
const STRONG = [[30, 20], [10, 20], [70, 30], [10, 10], [2, 0], [5, 5]];
const WEAK = STRONG.map(([a, b]) => [b, a]);
const file = (season, pts, teams, timed) => ({ season, games: 4, timed: timed !== false, league: league(pts, timed), second: { n: 130, pts: 165 }, misses: {}, teams });
const row = (s, pts, quick) => ({ s, league: by([100, 100, 300, 400, 50, 50].map((n, i) => [n, pts[i]])),
  misses: { rim: [1000, 1136, quick ? 404 : null, 1000], mid: [1000, 1100, quick ? 330 : null, 1000], three: [1000, 1125, quick ? 265 : null, 1000] } });
const PTS = [131, 113, 345, 440, 55, 52];
const INDEX_DATA = {
  starts: STARTS, season: 2026, open: true,
  seasons: [row(2007, PTS, false), row(2025, PTS, true), row(2026, PTS, true)],
  all: { league: league([200, 100, 300, 400, 50, 50]), second: { n: 140, pts: 180 }, misses: { rim: { quick: 0.404 }, mid: { quick: 0.33 }, three: { quick: 0.265 } }, games: 12, through: 2026 },
  stability: { often: by([0.5, 0.47, 0.5, 0.5, 0.7, 0.7]), worth: by([0.09, 0.11, 0.01, 0.08, 0.01, 0.03]) },
  gap: 0.998,
};
const FILES = {
  [INDEX]: INDEX_DATA,
  'possession_starts/2007.json': file(2007, [119, 108, 329, 416, 54, 47], { OLY: teamBlock(WEAK), CSK: teamBlock(STRONG) }, false),
  'possession_starts/2025.json': file(2025, [149, 113, 345, 440, 55, 52], { OLY: teamBlock(STRONG), PAN: teamBlock(WEAK) }),
  'possession_starts/2026.json': file(2026, PTS, { OLY: teamBlock(WEAK), PAN: teamBlock(STRONG) }),
};
const data = (change, files) => Object.assign({}, FILES, { [INDEX]: Object.assign({}, INDEX_DATA, change) }, files);
const open = (search, files, extra) => openPage({ page: 'possession-starts.html', body: 'ps-body', title: 'ps-title' }, search, files || data(), extra);

const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<title>[\s\S]*?<\/title>/g, ' ')
  .replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
/* without the name-only rows the phone layout uses */
const rows = html => html.split('<tr').slice(2).filter(r => !/^ class="ps-sub"/.test(r)).map(r => r.split('</tr>')[0].replace(/^[^>]*>/, ''));
const html = (p, id) => p.el(id).innerHTML;
const settle = async () => { for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r)); };
const choose = async (p, id, value) => { p.el(id).value = value; p.el(id).listeners.change.forEach(fn => fn({ target: p.el(id) })); await settle(); };
const PARTS = ['ps-season', 'ps-worth', 'ps-legend', 'ps-svg', 'ps-margin', 'ps-team', 'ps-rows', 'ps-misses', 'ps-notes'];
const everything = p => p.body + PARTS.map(id => html(p, id)).join('');
const BAD = /undefined|NaN|>null|Infinity/;

test('the real files load: no errors, nothing missing in the output, none of the words we do not use', async () => {
  const p = await open('', {});
  assert.deepEqual(p.errors, []);
  assert.deepEqual(p.replaced, []);
  assert.doesNotMatch(everything(p), BAD);
  assert.doesNotMatch(textOf(everything(p)), /\bppp\b|xPTS|chance of|probability|best after/i);
  assert.match(everything(p), /href="about\.html#possession-starts">How it works<\/a>/);
  assert.equal(p.el('ps-body').attrs['aria-busy'], undefined);
});

test('the real files: every season, all seasons, a team of another season and nonsense', async () => {
  const index = json(INDEX);
  const queries = index.seasons.map(r => '?season=' + r.s).concat('?season=all', '?season=2025&team=OLY', '?season=2021&team=CSK', '?season=1999&team=XXX');
  for (const q of queries) {
    const p = await open(q, {});
    assert.deepEqual(p.errors, [], q);
    assert.doesNotMatch(everything(p), BAD, q);
    assert.equal(rows(html(p, 'ps-worth')).length, 5, q);
    assert.ok(rows(html(p, 'ps-margin')).length > 10, q);
    assert.equal(rows(html(p, 'ps-rows')).length, 6, q);
  }
  assert.doesNotMatch(html(await open('?season=2021&team=CSK', {}), 'ps-team'), /value="CSK"/);
});

test('the cards in the order of the spec, one season menu above them', async () => {
  const p = await open('');
  const at = ['id="ps-season"', 'id="ps-worth-h"', 'id="ps-years-h"', 'id="ps-margin-h"', 'id="ps-one-h"', 'id="ps-miss-h"', 'id="ps-notes-h"'].map(x => p.body.indexOf(x));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
  assert.match(html(p, 'ps-season'), /value="all">All seasons<.*value="2026" selected>2026-27 so far<.*value="2007">2007-08</);
});

test('what a start is worth: the sentence, five rows, the lines for second chances and other starts', async () => {
  const p = await open('');
  const out = html(p, 'ps-worth');
  assert.match(textOf(out), /2026-27 so far Teams scored 1\.31 points per possession after a steal and 1\.10 /);
  assert.equal(rows(out).length, 5);
  assert.match(textOf(rows(out)[0]), /^Starts with a steal.*10% 1\.31 10 1\.05 100$/);
  assert.match(textOf(out), /Second chances: 13% of possessions/);
  assert.match(textOf(out), /Not in the table: 5% of possessions/);
});

test('a season without clocks has dashes for seconds and says why', async () => {
  const p = await open('?season=2007');
  assert.match(textOf(rows(html(p, 'ps-worth'))[0]), /10% 1\.19 \u2013 1\.05 100$/);
  assert.match(textOf(html(p, 'ps-worth')), /2007-08 has no running game clock/);
});

test('through the years: a line a start but the other ones, a legend with the same marks, the season on hover', async () => {
  const p = await open('');
  const svg = html(p, 'ps-svg');
  assert.deepEqual([...svg.matchAll(/<polyline class="ps-line ps-(\w+)"/g)].map(m => m[1]).sort(), ['rebound', 'score', 'steal', 'timeout', 'turnover']);
  assert.match(svg, /<title>2025-26: steal 1\.31, turnover 1\.13, rebound 1\.15, opp\. score 1\.10, timeout 1\.10<\/title>/);
  assert.match(svg, /<title>2026-27 so far:/);
  for (const k of STARTS.slice(0, 5)) assert.match(html(p, 'ps-legend'), new RegExp('ps-mark ps-' + k));
  assert.match(p.el('ps-svg').attrs['aria-label'], /2007-08 to 2026-27/);
});

test('margin: best first, the parts beside the total, a sentence and the note', async () => {
  const p = await open('');
  const out = html(p, 'ps-margin'), r = rows(out);
  assert.match(textOf(r[0]), /^Panathinaikos PAN \+21\.0 \+5\.0 \u22125\.0 \+20\.0 0\.0 \+1\.0 0\.0$/);
  assert.match(textOf(r[1]), /^Olympiacos OLY \u221221\.0/);
  assert.match(textOf(out), /Panathinaikos has the best margin/);
  assert.match(textOf(out), /may miss it by 0\.1 or 0\.2/);
  assert.match(textOf(out), /because the misses it forces and rebounds start its own possessions\./);
});

test('the notes: games with play-by-play, the margin rule left to its card', async () => {
  const notes = textOf(html(await open(''), 'ps-notes'));
  assert.match(notes, /All games with play-by-play count, playoffs included/);
  assert.match(notes, /A steal start follows a turnover where the ball was stolen\. Another turnover is one without a steal/);
  assert.doesNotMatch(notes, /The margin counts every possession/);
});

test('a team with no game in the margin yet is out of the margin table but in the team menu', async () => {
  const none = Object.assign(teamBlock(Array(6).fill([0, 0])), { g: 0 });
  const p = await open('?team=ZAL', data({}, { 'possession_starts/2026.json': file(2026, PTS, { OLY: teamBlock(STRONG), ZAL: none }) }));
  assert.equal(rows(html(p, 'ps-margin')).length, 1);
  assert.match(html(p, 'ps-team'), /value="ZAL" selected/);
  assert.doesNotMatch(everything(p), BAD);
});

test('one team: opens on the top team; per start the team, its opponents and the league', async () => {
  const p = await open('');
  assert.match(html(p, 'ps-team'), /value="PAN" selected/);
  const r = rows(html(p, 'ps-rows'));
  assert.equal(r.length, 6);
  assert.match(textOf(r[0]), /^Starts with a steal 1\.50 16% \u00b7 40 1\.10 11% \u00b7 30 1\.31 10% \u00b7 100$/);
  assert.match(textOf(r[4]), /^After its own timeout \u2013 2% \u00b7 5 /);
});

test('changing the season and the team, and the address following', async () => {
  const p = await open('');
  await choose(p, 'ps-season', '2025');
  assert.match(textOf(html(p, 'ps-worth')), /2025-26 Teams scored 1\.49/);
  assert.match(html(p, 'ps-team'), /value="OLY" selected/);
  await choose(p, 'ps-team', 'PAN');
  assert.match(html(p, 'ps-team'), /value="PAN" selected/);
  await choose(p, 'ps-season', '2007');   // PAN did not play: the top team of that season
  assert.match(html(p, 'ps-team'), /value="CSK" selected/);
  assert.deepEqual(p.replaced, ['possession-starts.html?season=2025', 'possession-starts.html?season=2025&team=PAN', 'possession-starts.html?season=2007&team=PAN']);
});

test('all seasons: the sums of the index, and the latest season for the teams, said so', async () => {
  const p = await open('?season=all&team=OLY');
  assert.match(textOf(html(p, 'ps-worth')), /All seasons Teams scored 2\.00 points/);
  assert.match(textOf(html(p, 'ps-margin')), /^Team tables show one season at a time\. 2026-27 so far /);
  assert.equal(textOf(html(p, 'ps-margin')).split('2026-27').length, 2);
  assert.match(html(p, 'ps-team'), /value="OLY" selected/);
  assert.match(textOf(html(p, 'ps-rows')), /^Team tables show one season at a time\. 2026-27 so far /);
  assert.ok(!p.asked.includes('possession_starts/2025.json'));
});

test('long rebounds: the answer and three rows, over the seasons with clocks', async () => {
  const p = await open('');
  const out = html(p, 'ps-misses');
  assert.match(textOf(out), /2025-26 to 2026-27 so far/);
  assert.match(textOf(out), /Less often than misses at the rim do\. After a missed three \(the long rebounds\), 27% of first shots/);
  assert.match(textOf(rows(out)[0]), /^At the rim 40% 1\.14 2,000$/);
  assert.equal(rows(out).length, 3);
});

test('between seasons nothing is \u201cso far\u201d', async () => {
  const p = await open('', data({ open: false }));
  assert.doesNotMatch(everything(p), /so far/);
});

test('a season file that fails leaves the other cards, and is asked for again when picked again', async () => {
  const p = await open('', data({}, { 'possession_starts/2026.json': null }));
  for (const id of ['ps-worth', 'ps-margin', 'ps-rows']) assert.match(textOf(html(p, id)), /couldn\u2019t be loaded/, id);
  assert.match(html(p, 'ps-svg'), /<polyline/);
  assert.equal(rows(html(p, 'ps-misses')).length, 3);
  assert.equal(p.errors.length, 1);
  assert.equal(p.el('ps-body').attrs['aria-busy'], undefined);
  await choose(p, 'ps-season', '2025');
  await choose(p, 'ps-season', '2026');
  assert.equal(p.asked.filter(f => f === 'possession_starts/2026.json').length, 2);
});

test('the index that does not load shows the load error', async () => {
  const p = await open('', { [INDEX]: null });
  assert.match(p.body, /Couldn&#39;t load the data/);
  assert.equal(p.errors.length, 1);
});

test('early in a season with no shot file: dashes, no error', async () => {
  const none = by([0, 0, 0, 0, 0, 0].map(() => ({ n: 0, pts: 0, sec: null, x: null })));
  const early = { season: 2026, games: 1, timed: true, league: Object.assign(none, { steal: { n: 8, pts: 9, sec: 5, x: null } }), second: { n: 2, pts: 2 }, misses: {},
    teams: { OLY: { g: 1, off: by(Array(6).fill([0, 0])), def: by(Array(6).fill([0, 0])), margin: by(Array(6).fill([0, 0])) } } };
  const index = { seasons: [{ s: 2026, league: by(Array(6).fill([0, 0])), misses: {} }], all: INDEX_DATA.all, stability: { often: by(Array(6).fill(null)), worth: by(Array(6).fill(null)) } };
  const p = await open('', data(index, { 'possession_starts/2026.json': early }));
  assert.deepEqual(p.errors, []);
  assert.doesNotMatch(everything(p), BAD);
  assert.match(textOf(html(p, 'ps-worth')), /Too few possessions yet/);
  assert.match(textOf(rows(html(p, 'ps-worth'))[0]), /100% \u2013 \u2013 \u2013 8$/);
  assert.match(textOf(html(p, 'ps-misses')), /Too few timed misses yet/);
});

test('a team code from the address or a file is escaped', async () => {
  const p = await open('', data({}, { 'possession_starts/2026.json': file(2026, PTS, { '<B>': teamBlock(STRONG) }) }));
  for (const id of ['ps-margin', 'ps-team', 'ps-rows']) assert.doesNotMatch(html(p, id), /<B>/, id);
});

/* A fetch that answers when the test says so. */
test('a season picked while another is loading wins', async () => {
  const waiting = [];
  const fetch = url => {
    const f = url.replace(/^data\//, '');
    const answer = { ok: f in FILES, status: 404, json: async () => FILES[f] };
    return f === 'possession_starts/2025.json' ? new Promise(done => waiting.push(() => done(answer))) : Promise.resolve(answer);
  };
  const p = await open('', {}, { fetch });
  await choose(p, 'ps-season', '2025');
  assert.match(textOf(html(p, 'ps-worth')), /Loading/);
  await choose(p, 'ps-season', '2007');
  waiting[0]();
  await settle();
  assert.match(textOf(html(p, 'ps-worth')), /2007-08/);
});
