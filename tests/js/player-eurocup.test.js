/* The Careers page's EuroCup card (page-harness.js): a table of its own under the season table, whose seasons count in
   nothing else on the page. The career and its clubs are made up. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open: openPage } = require('./page-harness.js');
const J = require('../../docs/career-jumps.js');
const { FIRST_EUROCUP_SEASON, LAST_ULEB_SEASON, seasonLabel } = require('../../docs/constants.js');

const FIGURES = ['ppg', 'rpg', 'oreb', 'dreb', 'apg', 'spg', 'bpg', 'tpg', 'fg2_pct', 'fg3_pct', 'ft_pct', 'pir'];
const figures = (at) => Object.fromEntries(FIGURES.map((k, i) => [k, at + i / 10]));
const row = (year, more = {}) => ({ season: seasonLabel(year), season_code: 'E' + year, team_code: 'AAA', team_name: 'Alpha', gp: 12,
  ...figures(5), source: 'box', ...more });
const AFTER = LAST_ULEB_SEASON + 1, NOW = LAST_ULEB_SEASON + 5;
const CUP = {
  seasons: [
    row(NOW, { ft_pct: null, gp: 3 }),
    row(AFTER, { team_code: 'BBB;CCC', team_name: 'Beta <b>& Sons / Gamma' }),
    row(LAST_ULEB_SEASON),
  ],
  career: { gp: 27, ...figures(7) },
};
const PLAYER = { code: 'T1', name: 'DOE, JOHN', seasons: [row(NOW - 1, { team_code: 'OLY', team_name: 'Olympiacos', ppg: 20 }),
  row(NOW - 2, { team_code: 'OLY', team_name: 'Olympiacos', ppg: 10 })], career: { gp: 24, ...figures(15) } };
const cupOf = seasons => ({ seasons, career: CUP.career });

async function open(eurocup) {
  const player = eurocup ? { ...PLAYER, eurocup } : PLAYER;
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, '?code=T1',
    { 'careers/T1.json': player, 'current/dashboard.json': { season: NOW } });
  p.player = await p.global.CareerData.player('T1');
  return p;
}
// the card as the page wrote it: from its opening tag to the next card
const card = p => /<div class="card" id="eurocup-card"[\s\S]*?(?=<div class="card" id="moves-card")/.exec(p.body)?.[0] ?? '';
const bodyRows = html => [...html.split('<tbody>')[1].split('</tbody>')[0].matchAll(/<tr[^>]*>[\s\S]*?<\/tr>/g)].map(m => m[0]);
const cells = tr => [...tr.matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(m => m[1].replace(/<[^>]*>/g, '').trim());
const heads = html => [...html.matchAll(/<th[^>]*>([^<]*)<\/th>/g)].map(m => m[1]);

test('the card comes right after the season table, with its words, rows newest first and the total row', async () => {
  const p = await open(CUP), html = card(p);
  assert.ok(p.body.indexOf('id="seasons-card"') < p.body.indexOf('id="eurocup-card"'));
  assert.match(html, /<div class="card-title">EuroCup<\/div>/);
  assert.ok(html.includes('Europe\u2019s second competition. Not part of the career totals above or of any record on this site.'));
  const rows = bodyRows(html).map(cells);
  assert.deepEqual(rows.map(r => r[0]), [seasonLabel(NOW), seasonLabel(AFTER), seasonLabel(LAST_ULEB_SEASON), 'EuroCup']);
  assert.deepEqual([rows[3][1], rows[3][2], rows[3][3]], ['\u2014', '27', '7.0']);
  assert.deepEqual(heads(html), ['Season', 'Team', 'GP', 'PPG', 'RPG', 'APG', 'SPG', 'BPG', 'TPG', 'PIR']);
  assert.match(html, /<table class="stat-table" aria-label="EuroCup seasons">/);
  assert.match(html, /<div id="eurocup-wrap" class="scroll-x">/);
  assert.doesNotMatch(html, /\u2020/);
  assert.deepEqual(p.errors, []);
});

test('the club is its name that season as text, without a link, and escaped', async () => {
  const html = card(await open(CUP)), rows = bodyRows(html);
  assert.doesNotMatch(html, /<a[ >]/);
  assert.ok(rows[1].includes('Beta &lt;b&gt;&amp; Sons / Gamma'));
  assert.ok(!html.includes('<b>'));
});

test('a figure that is not there is a dash, and the season being played is marked', async () => {
  const rows = bodyRows(card(await open(cupOf([row(NOW, { pir: null, ppg: null }), row(AFTER)]))));
  const now = cells(rows[0]);
  assert.deepEqual([now[3], now.at(-1)], ['\u2014', '\u2014']);
  assert.doesNotMatch(rows[0], /null|undefined|NaN/);
  assert.match(rows[0], /<tr class="current-szn">/);
  assert.match(rows[1], /<tr class="">/);
});

test('the tabs change the columns of both tables', async () => {
  const p = await open(CUP), buttons = ['scoring', 'shooting'].map(tab => {
    const b = { dataset: { tab }, classList: { add() {}, remove() {} }, addEventListener: (t, fn) => { b.click = fn; } };
    return b;
  });
  p.el('season-tabs').querySelectorAll = () => buttons;
  p.global.setupTabs(p.player);
  buttons[1].click();
  const cup = p.el('eurocup-wrap').innerHTML, season = p.el('table-wrap').innerHTML;
  for (const html of [season, cup]) assert.deepEqual(heads(html), ['Season', 'Team', 'GP', 'PPG', '2P%', '3P%', 'FT%']);
  assert.equal(cells(bodyRows(cup)[0]).at(-1), '\u2014');   // no free throw tried
  assert.equal(bodyRows(cup).length, 4);
});

test('a sort of the season table leaves the EuroCup rows alone', async () => {
  const p = await open(CUP);
  const th = { dataset: { col: 'ppg' }, addEventListener: (t, fn) => { th.click = fn; } };
  p.global.document.querySelectorAll = () => [th];
  p.global.setupSort(p.player);
  p.el('eurocup-wrap').innerHTML = 'untouched';
  th.click();
  th.click();
  assert.deepEqual(bodyRows(p.el('table-wrap').innerHTML).map(r => cells(r)[3]), ['10.0', '20.0', '15.0']);
  assert.equal(p.el('eurocup-wrap').innerHTML, 'untouched');
  assert.doesNotMatch(card(p), /data-col/);     // its headers are not ones to sort by
});

test('without EuroCup games there is no card and no shortcut', async () => {
  for (const none of [undefined, null]) {
    const p = await open(none);
    assert.ok(!p.body.includes('id="eurocup-card"'));
    assert.equal(p.el('to-eurocup-card').hidden, true);
    assert.deepEqual(p.errors, []);
  }
  const ids = J.CARDS.map(c => c[0]);
  assert.deepEqual(J.CARDS[ids.indexOf('seasons-card') + 1], ['eurocup-card', 'EuroCup']);
});

test('the hero, the chart, the season table with its career row and the saved picture do not change with the card', async () => {
  const [without, withCup] = [await open(), await open(CUP)];
  const plain = html => html.replace(/>\s+</g, '><');
  assert.equal(plain(withCup.body.replace(card(withCup), '')), plain(without.body));
  const picture = p => JSON.stringify(p.global.ShareCard.careerModel(p.player, { name: 'John Doe', honours: [], current: NOW, early: '' }));
  assert.equal(picture(withCup), picture(without));
});

test('the ULEB Cup note only for a player with a season under that name', async () => {
  const note = `Called the ULEB Cup until ${seasonLabel(LAST_ULEB_SEASON)}. Our data starts in ${seasonLabel(FIRST_EUROCUP_SEASON)}.`;
  assert.equal(note, 'Called the ULEB Cup until 2007-08. Our data starts in 2002-03.');
  for (const [seasons, has] of [[CUP.seasons, true], [[row(LAST_ULEB_SEASON)], true], [[row(FIRST_EUROCUP_SEASON)], true],
    [[row(NOW), row(AFTER)], false]]) {
    const html = card(await open(cupOf(seasons)));
    assert.equal(html.includes(note), has, seasons.map(s => s.season).join());
    assert.equal(/ULEB|Our data/.test(html), has);
  }
});
