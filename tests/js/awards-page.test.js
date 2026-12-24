/* The Awards page as a whole (page-harness.js). The winners are made up, so nothing here changes with a new season. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open: openPage } = require('./page-harness.js');

const row = (s, a, c, n, t, more) => ({ s, a, c, n, t, ...more });
const INDEX = {
  first: 2004, numbers_from: 2007, not_awarded: [2019], rs_trophy: 2021,
  rows: [
    row(2025, 'mvp', '003469', 'VEZENKOV, SASHA', 'OLY'), row(2025, 'f4mvp', '013380', 'FOURNIER, EVAN', 'OLY'),
    row(2025, 'first', '003469', 'VEZENKOV, SASHA', 'OLY'), row(2025, 'second', '005791', 'TAVARES, WALTER', 'MAD'),
    row(2025, 'defender', '005791', 'TAVARES, WALTER', 'MAD'), row(2025, 'rising', '010042', 'MONTERO, JEAN', 'PAM'),
    row(2025, 'scorer', '003469', 'VEZENKOV, SASHA', 'OLY', { one: true }), row(2025, 'coach', 'CAA', '<b>Coach</b>', 'OLY'),
    row(2004, 'mvp', null, 'Old <Player>', 'Scavolini Pesaro'),
  ],
  titles: { '003469': [[2025, 'OLY']] },
  names: { '003469': 'VEZENKOV, SASHA' },
};
const top = (c, n, v, t = 'OLY') => ({ c, n, t, gp: 30, v });
const five = [top('003469', 'VEZENKOV, SASHA', 23.1), top('009846', 'BRYANT, <ELIJAH>', 20.6, 'HTA')];
const DETAILS = {
  2025: {
    lists: {
      pir: { n: 2, top: five }, young: { n: 1, top: five }, pts: { n: 2, top: five }, f4: { n: 2, top: five },
      impact: { n: 1, top: [top('007975', 'FRANCISCO, SYLVAIN', 8.06, 'ZAL')] }, def: { n: 1, top: [top('005791', 'TAVARES, WALTER', 4.85, 'MAD')] },
      clubs: { n: 2, top: [{ t: 'OLY', w: 31, l: 12, v: 7.73 }, { t: 'MAD', w: 28, l: 16, v: 5.21 }] },
    },
    win: {
      mvp: [{ gp: 34, pir: [23.1, 1], impact: [1.86, 39] }], f4mvp: [{ gp: 2, f4: [15.5, 10], pts: 15 }],
      first: [{ gp: 34, pir: [23.1, 1], impact: [1.86, 39] }], second: [{ gp: 30, pir: [15, null] }],
      defender: [{ gp: 39, def: [4.85, 1] }], rising: [{ gp: 32, young: [16.4, 1] }], scorer: [{ gp: 34, pts: [19.4, 1] }],
      coach: [{ w: 31, l: 12, finish: 'title', rating: 7.73, place: 1, of: 20 }],
    },
  },
};
const FILES = { 'awards/index.json': INDEX, 'awards/details.json': DETAILS };
const open = (search, files) => openPage({ page: 'awards.html', body: 'aw-body', title: 'aw-title' }, search, { ...FILES, ...files });

const ENTITY = { '&middot;': '·', '&ldquo;': '“', '&rdquo;': '”', '&rsquo;': '’', '&ndash;': '–' };
const textOf = html => html.replace(/&\w+;/g, e => ENTITY[e] || e).replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const panel = p => p.el('aw-panel').innerHTML;
const fire = (p, id, type, target) => p.el(id).listeners[type].forEach(fn => fn({ target }));
const click = (p, id, dataset) => fire(p, id, 'click', { closest: () => ({ dataset }) });
const clean = html => assert.doesNotMatch(textOf(html), /undefined|NaN|null/);

test('every tab renders, with its winners and numbers', async () => {
  const want = {
    mvp: /Sasha Vezenkov .*23\.1 PIR · 1st .*Impact \+1\.86 · 39th/,
    f4mvp: /Evan Fournier .*15\.0 points, 15\.5 PIR · 10th/,
    all: /First Team .*Sasha Vezenkov .*23\.1 PIR · 1st .*Second Team .*Walter Tavares .*15\.0 PIR · too few games to rank/,
    defender: /Walter Tavares .*Defensive impact \+4\.85 · 1st/,
    rising: /Jean Montero .*16\.4 PIR · 1st/,
    scorer: /Sasha Vezenkov S\. Vezenkov one source .*19\.4 points · 1st/,
    coach: /31–12 · Champions rating \+7\.7, 1st of 20/,   // the rating on its own line
    most: /Sasha Vezenkov/,
  };
  for (const [key, re] of Object.entries(want)) {
    const p = await open('?award=' + key);
    assert.match(textOf(panel(p)), re, key);
    assert.equal(p.el('aw-tab-' + key).attrs['aria-selected'], 'true', key);
    clean(panel(p));
    assert.deepEqual(p.errors, [], key);
    assert.deepEqual(p.replaced, [], key);
  }
});

test('a plain or bad address is the MVP tab; a tab changes the address', async () => {
  for (const q of ['', '?award=xyz', '?award=']) {
    const p = await open(q);
    assert.equal(p.el('aw-tab-mvp').attrs['aria-selected'], 'true', q);
  }
  const p = await open('');
  click(p, 'aw-panel-tabs', { key: 'scorer' });
  assert.match(textOf(panel(p)), /19\.4 points/);
  click(p, 'aw-panel-tabs', { key: 'mvp' });
  assert.deepEqual(p.replaced, ['awards.html?award=scorer', 'awards.html?award=mvp']);
});

test('the MVP tab: headline, notes, seasons newest first, links', async () => {
  const p = await open('');
  const html = panel(p), text = textOf(html);
  assert.match(text, /1 of 1 MVP since 2025-26 also led the league in PIR, and 0 of 1 was in the top ten by impact\./);
  assert.match(text, /Voters also weigh team success, defence and big moments, which PIR does not show\./);
  assert.match(text, /PIR, the league’s performance index, is averaged over the regular season and Top 16\. Impact also counts the playoffs\./);
  assert.match(text, /2025-26 .*2019-20 Not awarded: the season was stopped .*2004-05/);
  assert.match(html, /href="player\.html\?code=003469"/);
  assert.match(html, /href="clubs\.html\?team=OLY&amp;season=2025"/);
  assert.match(html, /href="seasons\.html\?season=2025"/);
  assert.doesNotMatch(html, /one source/);
});

test('a 2004-05 winner without a code: no link to a player or club, no logo, text escaped', async () => {
  const p = await open('');
  const old = panel(p).split('<li').find(s => s.includes('Old &lt;Player&gt;'));
  assert.match(textOf(old), /Scavolini Pesaro .*before our data/);
  assert.doesNotMatch(old, /player\.html|clubs\.html|<img|<button|<Player>/);
});

test('a top five opens under the season and closes again, the winner in bold', async () => {
  const p = await open('');
  assert.match(panel(p), /<button [^>]*id="aw-btn-2025"[^>]*aria-expanded="false"[^>]*aria-controls="aw-top-2025"/);
  click(p, 'aw-panel', { open: '2025' });
  const box = p.el('aw-top-2025');
  assert.equal(box.hidden, false);
  assert.equal(p.el('aw-btn-2025').attrs['aria-expanded'], 'true');
  assert.match(textOf(box.innerHTML), /By PIR .*Sasha Vezenkov .*23\.1 .*By impact .*Sylvain Francisco .*\+8\.06/);
  assert.match(box.innerHTML, /<b>(<a [^>]*>)?Sasha Vezenkov/);
  assert.doesNotMatch(box.innerHTML, /<b>(<a [^>]*>)?Sylvain|<ELIJAH>|<Elijah>/);
  click(p, 'aw-panel', { open: '2025' });
  assert.equal(box.hidden, true);
  assert.equal(p.el('aw-btn-2025').attrs['aria-expanded'], 'false');
});

test('each tab opens its own list', async () => {
  const want = {
    f4mvp: /By PIR in the Final Four/, all: /By PIR .*By impact/, defender: /By defensive impact .*\+4\.85/,
    rising: /Under 22, by PIR/, scorer: /By points a game/, coach: /Clubs by rating .*Olympiacos OLY 31–12 · \+7\.7/,
  };
  for (const [key, re] of Object.entries(want)) {
    const p = await open('?award=' + key);
    click(p, 'aw-panel', { open: '2025' });
    assert.match(textOf(p.el('aw-top-2025').innerHTML), re, key);
    clean(p.el('aw-top-2025').innerHTML);
  }
});

test('a coach is linked to the coach page and escaped', async () => {
  const p = await open('?award=coach');
  assert.match(panel(p), /href="coaches\.html\?code=CAA"><span class="pn-full">&lt;b&gt;Coach&lt;\/b&gt;</);
  assert.doesNotMatch(panel(p), /<b>Coach/);
});

test('one source is marked in words and explained once under the list', async () => {
  const p = await open('?award=scorer');
  assert.equal((panel(p).match(/class="aw-one">one source</g) || []).length, 1);
  assert.match(textOf(panel(p)), /“One source”: only Wikipedia’s list/);
  assert.match(textOf(panel(p)), /not the Final Four/);
});

test('a season without numbers yet: the winner, no button, no undefined', async () => {
  const p = await open('', { 'awards/details.json': {} });
  assert.doesNotMatch(panel(p), /<button/);
  assert.match(textOf(panel(p)), /Sasha Vezenkov/);
  assert.doesNotMatch(textOf(panel(p)), /before our data.*2019-20/);   // 2025-26 is not before it
  clean(panel(p));
});

test('most honours: 25 players, then all of them', async () => {
  const rows = Array.from({ length: 30 }, (_, i) => row(2025, 'first', 'X' + i, 'PLAYER, ' + String.fromCharCode(65 + i % 26) + i, 'OLY'));
  const p = await open('?award=most', { 'awards/index.json': { ...INDEX, rows, titles: {} } });
  const count = () => panel(p).split('<tbody>')[1].split('<tr').length - 1;
  assert.equal(count(), 25);
  assert.match(textOf(panel(p)), /Show all 30/);
  assert.match(textOf(panel(p)), /Awards since 2004-05, titles since 2007-08/);
  assert.match(textOf(panel(p)), /A title counts for a player whose last EuroLeague club that season was the champion/);
  click(p, 'aw-panel', { all: '1' });
  assert.equal(count(), 30);
  assert.doesNotMatch(panel(p), /Show all/);
});

test('most honours: equal totals share a place', async () => {
  const one = (c, n, a) => row(2025, a, c, n, 'OLY');
  const rows = [one('A', 'AAA, A', 'mvp'), one('A', 'AAA, A', 'first'), one('B', 'BBB, B', 'first'), one('C', 'CCC, C', 'first'), one('D', 'DDD, D', 'rising'),
    one('E', 'EEE, E', 'first'), one('E', 'EEE, E', 'second')];
  const p = await open('?award=most', { 'awards/index.json': { ...INDEX, rows, titles: {} } });
  assert.deepEqual([...panel(p).matchAll(/class="rk">(\d+)</g)].map(m => +m[1]), [1, 1, 3, 3, 3]);
});

test('after Show all the focus is on the first new row, on its link or on the row itself', async () => {
  for (const link of [{ focus() { this.focused = true; } }, null]) {
    const p = await open('?award=most');
    const newRow = () => ({ attrs: {}, querySelector: () => link, setAttribute(k, v) { this.attrs[k] = v; }, focus() { this.focused = true; } });
    const rows = Array.from({ length: 30 }, newRow);
    p.el('aw-panel').querySelectorAll = () => rows;
    click(p, 'aw-panel', { all: '1' });
    if (link) assert.deepEqual([link.focused, rows[25].focused, rows[25].attrs], [true, undefined, {}]);
    else assert.deepEqual([rows[25].focused, rows[25].attrs], [true, { tabindex: '-1' }]);
    assert.ok(rows.every((r, i) => i === 25 || !r.focused));
  }
});

test('a season with only the Top Scorer: its tab has it, the others have no row for it', async () => {
  const rows = [row(2026, 'scorer', '003469', 'VEZENKOV, SASHA', 'OLY'), ...INDEX.rows];
  for (const key of ['mvp', 'all', 'scorer', 'coach', 'most']) {
    const p = await open('?award=' + key, { 'awards/index.json': { ...INDEX, rows } });
    assert.equal(/2026-27/.test(textOf(panel(p))), key === 'scorer', key);
    clean(panel(p));
    assert.deepEqual(p.errors, [], key);
  }
});

test('a file that does not load shows the load error', async () => {
  for (const file of Object.keys(FILES)) {
    const p = await open('', { [file]: null });
    assert.match(p.body, /Couldn&#39;t load the data/, file);
    assert.equal(p.errors.length, 1, file);
  }
});

test('the real files: every tab renders without an error', async () => {
  for (const key of ['mvp', 'f4mvp', 'all', 'defender', 'rising', 'scorer', 'coach', 'most']) {
    const p = await openPage({ page: 'awards.html', body: 'aw-body', title: 'aw-title' }, '?award=' + key);
    clean(panel(p));
    assert.deepEqual(p.errors, [], key);
    if (key !== 'most') assert.match(textOf(panel(p)), /2004-05/, key);
  }
});

test('the Top Scorer note takes the first regular-season trophy from the file', async () => {
  const p = await open('?award=scorer');
  assert.match(textOf(panel(p)), /From 2021-22 the trophy is given after the regular season/);
});
