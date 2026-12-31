const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel, SUPRO_CREDIT } = require('../../docs/constants.js');
const H = require('../../docs/home-court-core.js');

const SPEC = { page: 'home-court.html', body: 'hc-body' };
const FILE = 'home_court.json';
const data = () => json(FILE);

const plotly = () => {
  const drawn = [];
  return { drawn, extra: { Plotly: { newPlot: (el, traces, layout) => drawn.push({ el, traces, layout }), react() {} } } };
};
/* A season's name is in a span of its own, so that it is not broken at its hyphen; the tests read the text without it. */
const plain = html => html.replace(/<span class="hc-nowrap">([^<]*)<\/span>/g, '$1');
const load = async (files, extra) => {
  const p = await open(SPEC, '', files, extra);
  await new Promise(r => setImmediate(r));   // charts wait for Plotly
  return Object.assign(p, { raw: p.body, body: plain(p.body) });
};
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const card = (body, id) => (body.split('id="' + id + '"')[1] || '').split('</section>')[0];
const rows = html => html.split('<tbody>').slice(1).flatMap(part => part.split('</tbody>')[0].split('<tr>').slice(1));
const IDS = ['hc-worth', 'hc-sources', 'hc-closed', 'hc-crowds', 'hc-abroad', 'hc-clubs', 'attendance', 'hc-seasons'];

test('the real file: every title and text, two charts and the parts in order', async () => {
  const stub = plotly(), d = data(), p = await load({}, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 2);
  for (const chart of stub.drawn) assert.equal(chart.el.hidden, false);
  assert.ok(p.body.includes(esc(d.lede)));
  for (const part of Object.values(d.parts)) {
    for (const text of [part.title, part.text, part.note].filter(Boolean)) assert.ok(p.body.includes(esc(text)), text);
  }
  const at = IDS.map(id => p.body.indexOf('id="' + id + '"'));
  assert.ok(at.every(i => i >= 0) && at.join() === [...at].sort((a, b) => a - b).join(), at.join());
  assert.equal((p.body.match(/class="hc-tile"/g) || []).length, 4);
  assert.ok(p.body.includes('about.html#home-court'));
  assert.equal(plain(p.el('hc-since').innerHTML), ' since ' + seasonLabel(d.first));
});

test('without Plotly all texts, rows and tables are there and nothing is thrown', async () => {
  const d = data(), p = await load();
  assert.deepEqual(p.errors, []);
  assert.equal((p.body.match(/<figure class="hc-figure" id="hc-fig-\w+" hidden>/g) || []).length, 2);
  assert.equal((card(p.body, 'hc-sources').match(/class="hc-row"/g) || []).length, 7);
  assert.equal((card(p.body, 'hc-closed').match(/class="hc-row"/g) || []).length, 4);
  assert.equal((card(p.body, 'hc-crowds').match(/class="hc-row"/g) || []).length, 10);
  assert.equal(rows(card(p.body, 'hc-abroad')).length, d.abroad.rows.length);
  assert.equal((card(p.body, 'hc-clubs').match(/class="hc-row"/g) || []).length, d.clubs.length);
  assert.equal(rows(card(p.body, 'attendance')).length, d.crowds.rows.length + d.largest.length);
  assert.equal(rows(card(p.body, 'hc-seasons')).length, d.rows.length);
});

test('the two crowd charts are numbered, each saying what it counts', async () => {
  const c = card((await load()).body, 'hc-crowds');
  const [, wins, edge] = c.split('<h3 ');
  assert.match(wins, /1\. As it looks: home wins[\s\S]*not allowing for the opponent/);
  assert.match(edge, /2\. Allowing for the opponent/);
});

test('the clubs are not a ranking: the file\'s order, no sorting, one colour', async () => {
  const d = data(), c = card((await load()).body, 'hc-clubs');
  assert.deepEqual([...c.matchAll(/clubs\.html\?team=([A-Z]+)"/g)].map(m => m[1]), d.clubs.map(x => x.c));
  assert.ok(!/<button|<select|hc-gain|hc-loss|hc-best|hc-worst/.test(c.replace(/<button[^>]*class="share-btn"[^>]*>[^<]*<\/button>/, '')));
  assert.equal(new Set([...c.matchAll(/class="(hc-dot[^"]*)"/g)].map(m => m[1])).size, 1);
});

test('the clubs are named in full at every width, so that the order can be seen', async () => {
  const p = await load(), c = card(p.body, 'hc-clubs');
  const names = require('node:vm').runInContext('TEAM_NAMES', p.global);
  for (const club of data().clubs) assert.ok(c.includes('>' + esc(names[club.c]) + '<'), names[club.c]);
  assert.ok(!c.includes('team-name-code'));
});

test('a season\'s name is never broken at its hyphen', async () => {
  const p = await load();
  const left = html => html.replace(/<span class="hc-nowrap">[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').match(/\d{4}-\d{2}/g);
  assert.equal(left(p.raw), null);
  assert.equal(left(p.el('hc-since').innerHTML), null);
});

test('the ranges are said to be how far luck could have moved a figure', async () => {
  const p = await load(), said = '± = how far luck could have moved the figure';
  for (const id of ['hc-sources', 'hc-closed', 'hc-crowds', 'hc-clubs', 'hc-seasons']) assert.ok(card(p.body, id).includes(said), id);
  assert.ok(card(p.body, 'hc-worth').includes('The thin line through a dot shows how far luck could have moved the figure.'));
  assert.ok(!p.body.includes('luck alone gives'));
  assert.ok(card(p.body, 'hc-clubs').includes('How many more points a game home is worth to each club than to the league in the '
    + 'same seasons. The middle line is the league; to the right of it home is worth more. ' + said + '.'));
});

test('the two pairs say where their scale starts, when it starts at 0', async () => {
  assert.ok(card((await load()).body, 'hc-closed').includes('The scale starts at 0.'));
  const d = data();
  d.spans.closed.v = 0.5;   // its range reaches below 0
  assert.ok(!card((await load({ [FILE]: d })).body, 'hc-closed').includes('The scale starts at 0.'));
});

test('every season: newest first, the SuproLeague in its own row, unknown crowds named', async () => {
  const d = data(), table = rows(card((await load()).body, 'hc-seasons'));
  const of = label => table.find(r => r.includes('>' + label + '<'));
  assert.ok(table[0].includes(seasonLabel(d.rows.at(-1).s)));
  assert.ok(table.at(-1).includes(seasonLabel(d.first)));
  assert.match(of('2000-01 SuproLeague'), /seasons\.html\?season=2000s"/);
  assert.match(of('2000-01 EuroLeague'), /seasons\.html\?season=2000"/);
  const unknown = d.rows.find(r => r.crowd === null);
  assert.ok(of(seasonLabel(unknown.s)).includes('not known') && !of(seasonLabel(unknown.s)).includes('<td>0</td>'));
  assert.match(of(seasonLabel(d.no_crowds)), /mostly without spectators/);
});

test('the season being played is "so far", and none without one', async () => {
  const d = data();
  if (!d.current) d.current = d.rows.at(-1).s;
  d.crowds.s = d.current;
  const now = (await load({ [FILE]: d })).body;
  assert.ok(rows(card(now, 'hc-seasons'))[0].includes('so far'));
  assert.ok(card(now, 'attendance').includes('This season’s clubs'));
  d.rows = d.rows.filter(r => r.s !== d.current);
  d.current = null;
  d.crowds.s = d.rows.at(-1).s;
  d.abroad.rows = d.abroad.rows.filter(r => r.s <= d.crowds.s);
  d.largest = d.largest.filter(r => r.s <= d.crowds.s);
  for (const part of Object.values(d.parts)) part.note = null;
  const stub = plotly(), p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 2);
  assert.ok(!/so far|this season/i.test(p.body));
  assert.ok(p.body.includes('Clubs in ' + seasonLabel(d.crowds.s)));
  assert.ok(!p.body.includes('undefined') && !p.body.includes('>null<') && !p.body.includes('NaN'));
});

test('the largest crowds link to the season, and to Replay where there is one', async () => {
  const d = data(), table = rows(card((await load()).body, 'attendance')).slice(d.crowds.rows.length);
  assert.equal(table.length, d.largest.length);
  d.largest.forEach((g, i) => {
    assert.ok(table[i].includes(g.crowd.toLocaleString('en-US')));
    assert.ok(table[i].includes('seasons.html?season=' + g.s + '"'), g.s);
    assert.equal(table[i].includes('replay.html?season=' + g.s + '&amp;game=' + g.g + '"'), !!g.r, g.s + ' ' + g.g);
  });
});

test('a SuproLeague game says so and FIBA is credited', async () => {
  const d = data();
  d.largest[0] = { c: 'PAN', o: 'BAR', s: 2000, g: 1001, dt: '2001-01-10', crowd: 30000, hs: 70, as: 60, comp: 'S' };
  const p = await load({ [FILE]: d });
  const top = rows(card(p.body, 'attendance'))[d.crowds.rows.length];
  assert.match(top, /2000-01 SuproLeague/);
  assert.match(top, /seasons\.html\?season=2000s"/);
  assert.ok(p.body.includes(SUPRO_CREDIT));
});

test('a season of FIBA shows its mark and credit, and none without one', async () => {
  const d = data(), p = await load();
  assert.ok(p.body.includes('statistics by <a href="https://www.fiba.basketball'));
  assert.match(rows(card(p.body, 'hc-seasons')).at(-1), /title="Statistics by FIBA"/);
  assert.match(rows(card(p.body, 'hc-abroad'))[0], /title="Statistics by FIBA"/);
  d.first = 2000;
  d.rows = d.rows.filter(r => r.s >= 2000);
  d.abroad.rows = d.abroad.rows.filter(r => r.s >= 2000);
  d.largest = d.largest.filter(r => r.s >= 2000);
  delete d.spans.old;
  const q = await load({ [FILE]: d });
  assert.ok(!q.body.includes('statistics by <a') && !q.body.includes('title="Statistics by FIBA"'));
});

test('a part without its figures is left out, with its tile and without an empty heading', async () => {
  const d = data(), stub = plotly();
  for (const key of Object.keys(d.parts)) d.parts[key] = null;
  d.spans = {};
  d.crowds = null;
  d.largest = [];
  d.lede = null;
  const p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.deepEqual(IDS.filter(id => p.body.includes('id="' + id + '"')), ['hc-seasons']);
  assert.ok(!/<h2[^>]*><\/h2>/.test(p.body));
  assert.equal((p.body.match(/class="hc-tile"/g) || []).length, 1);
  assert.equal(stub.drawn.length, 0);
});

test('without crowds of a season the attendance part keeps its other list', async () => {
  const d = data();
  d.crowds = null;
  const c = card((await load({ [FILE]: d })).body, 'attendance');
  assert.deepEqual([...c.matchAll(/<h3[^>]*>([^<]*)</g)].map(m => m[1]), ['The largest crowds']);
  assert.equal(rows(c).length, d.largest.length);
});

test('a file that does not load', async () => {
  const p = await load({ [FILE]: null });
  assert.ok(p.body.includes('Couldn&#39;t load the data'), p.body);
});

test('names with markup or an apostrophe are escaped', async () => {
  const d = data();
  d.abroad.rows[0].city = 'BAD<img src=x> O\'Brien';
  d.abroad.rows[0].country = '<i>y</i>';
  d.clubs[0].c = '<b>z</b>';
  d.lede = '<i>lede</i>';
  const p = await load({ [FILE]: d });
  assert.ok(!/<img src=x|<i>y<\/i>|<b>z<\/b>|<i>lede/.test(p.body));
  assert.ok(p.body.includes('BAD&lt;img src=x&gt; O&#39;Brien'));
});

test('a link to a part scrolls to it', async () => {
  const p = await load({}, { location: { search: '', hash: '#attendance', pathname: '/home-court.html' } });
  assert.ok(p.el('attendance').scrolls.length >= 1);
});

test('the figures on the page are those of the core', async () => {
  const d = data(), p = await load();
  for (const t of H.headTiles(d)) assert.ok(p.body.includes('>' + t.value + '<'), t.value);
  for (const r of H.clubRows(d)) assert.ok(p.body.includes('>' + r.text + '<'), r.text);
});

const BUTTONS = ['worth', 'sources', 'closed', 'crowds', 'abroad', 'clubs', 'attendance'];
const shown = p => BUTTONS.filter(k => p.el('sc-' + k) && !p.el('sc-' + k).hidden);

test('a button under every finding, those of the charts once the charts are drawn', async () => {
  const d = data(), without = await load();
  assert.deepEqual(shown(without), ['sources', 'closed', 'crowds', 'abroad', 'clubs']);
  const p = await load({}, plotly().extra);
  assert.deepEqual(shown(p), BUTTONS);
  for (const key of BUTTONS) {
    const id = key === 'attendance' ? key : 'hc-' + key;
    assert.ok(card(p.body, id).includes('id="sc-' + key + '" aria-label="Download image: ' + esc(d.parts[key].title) + '"'), key);
    assert.ok(card(p.body, id).trimEnd().endsWith('Download image</button>'), key);
    assert.equal(p.el('sc-' + key).listeners.click.length, 1, key);
  }
});

test('a finding that is missing has no button', async () => {
  const d = data();
  d.parts.closed = null;
  d.parts.attendance = null;
  const p = await load({ [FILE]: d }, plotly().extra);
  assert.deepEqual(p.errors, []);
  assert.deepEqual(shown(p), ['worth', 'sources', 'crowds', 'abroad', 'clubs']);
});
