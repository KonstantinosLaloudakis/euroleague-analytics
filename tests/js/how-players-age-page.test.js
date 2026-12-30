const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');

const SPEC = { page: 'how-players-age.html', body: 'pa-body' };
const FILE = 'aging.json';
const data = () => json(FILE);

const plotly = () => {
  const drawn = [];
  return { drawn, extra: { Plotly: { newPlot: (el, traces, layout) => drawn.push({ el, traces, layout }), react() {} } } };
};
const load = async (files, extra, search = '') => {
  const p = await open(SPEC, search, files, extra);
  await new Promise(r => setImmediate(r));   // charts wait for Plotly
  return p;
};
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');

test('the real file: every title and text, seven charts and the sections', async () => {
  const stub = plotly(), d = data(), p = await load({}, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 7);
  for (const chart of stub.drawn) assert.equal(chart.el.hidden, false);
  assert.ok(p.body.includes(esc(d.lede)));
  for (const part of Object.values(d.parts)) {
    for (const text of [part.title, part.text, part.note].filter(Boolean)) assert.ok(p.body.includes(esc(text)), text);
  }
  assert.equal((p.body.match(/role="img" aria-label="[^"]+"/g) || []).length, 7);
  for (const heading of ['Youngest and oldest', 'The best scorer at every age', 'This season’s clubs by age', 'Every season']) {
    assert.ok(p.body.includes('>' + heading + '<'), heading);
  }
  assert.ok(p.body.includes('id="records"'));
  assert.ok(p.body.includes('about.html#how-players-age'));
  assert.ok(p.body.includes('Since 1991-92. Qualifying rounds are not counted. ' + d.unknown.players + ' players without a known birth date are left out.'));
  assert.equal((p.body.match(/class="pa-change"/g) || []).length, d.skills.length + d.eras.length);
  const rows = (p.body.split('id="pa-seasons"')[1] || '').match(/<th scope="row"/g);
  assert.equal(rows.length, d.rows.length);
  assert.ok(p.body.indexOf(seasonLabel(d.rows.at(-1).s), p.body.indexOf('id="pa-seasons"')) < p.body.indexOf(seasonLabel(d.rows[0].s), p.body.indexOf('id="pa-seasons"')));
});

test('without Plotly all texts and lists are there and nothing is thrown', async () => {
  const d = data(), p = await load();
  assert.deepEqual(p.errors, []);
  assert.ok(p.body.includes(esc(d.parts.eras.text)));
  assert.equal((p.body.match(/<figure class="pa-figure" id="pa-fig-\w+" hidden>/g) || []).length, 7);
  const oldest = d.by_age.at(-1);
  assert.ok(p.body.includes('code=' + oldest.c), 'best scorer links');
  assert.ok(p.body.includes('code=' + d.lists.play.young[0].c));
});

test('a file that does not load', async () => {
  const p = await load({ [FILE]: null });
  assert.ok(p.body.includes('Couldn&#39;t load the data'), p.body);
});

test('a name with markup is escaped', async () => {
  const d = data();
  d.lists.play.young[0].n = 'BAD<img src=x>, A';
  d.by_age[0].n = 'BAD<img src=y>, B';
  d.lede = '<i>x</i>';
  const p = await load({ [FILE]: d });
  assert.ok(!/<img src=[xy]/i.test(p.body) && !p.body.includes('<i>x</i>'));
  assert.ok(/&lt;img/i.test(p.body));
});

test('no season being played, and parts without a note or a sentence', async () => {
  const d = data(), stub = plotly();
  d.rows = d.rows.filter(r => r.s !== d.current);
  d.current = null;
  d.clubs = { s: d.rows.at(-1).s, rows: d.clubs.rows };
  for (const part of Object.values(d.parts)) part.note = null;
  delete d.parts.skills.text;
  const p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 7);
  assert.ok(!p.body.includes('so far') && !p.body.includes('this season') && !p.body.includes('This season'));
  assert.ok(p.body.includes('Clubs by age in ' + seasonLabel(d.clubs.s)));
  assert.ok(!p.body.includes('undefined') && !p.body.includes('>null<'));
});

test('the season being played: open dots and "so far"', async () => {
  const d = data(), stub = plotly();
  assert.ok(d.current, 'the file has a season being played');
  const p = await load({}, stub.extra);
  assert.ok(p.body.includes('so far'));
  assert.ok(JSON.stringify(stub.drawn.map(c => c.traces)).includes('so far'));
});

test('a link opens its list', async () => {
  const d = data(), p = await load({}, {}, '?list=pts20&end=old');
  const rows = p.body.split('id="pa-rows"')[1].split('</table>')[0];
  assert.ok(rows.includes('code=' + d.lists.pts20.old[0].c));
  assert.match(p.body, /<option value="pts20" selected>/);
  assert.match(p.body, /id="pa-old" aria-pressed="true"/);
  const bad = await load({}, {}, '?list=zzz&end=x');
  assert.deepEqual(bad.errors, []);
  assert.ok(bad.body.split('id="pa-rows"')[1].includes('code=' + d.lists.play.young[0].c));
});

test('choosing a list or an end changes the rows and the address', async () => {
  const d = data(), p = await load({}, {}, '?x=1');
  p.el('pa-list').value = 'reb10';
  p.el('pa-list').listeners.change.forEach(fn => fn());
  assert.ok(p.el('pa-rows').innerHTML.includes('code=' + d.lists.reb10.young[0].c));
  assert.ok(p.el('pa-rows').innerHTML.includes('>Rebounds<'));
  assert.equal(p.replaced.at(-1), '/how-players-age.html?x=1&list=reb10#records');
  p.el('pa-old').listeners.click.forEach(fn => fn());
  assert.ok(p.el('pa-rows').innerHTML.includes('code=' + d.lists.reb10.old[0].c));
  assert.equal(p.replaced.at(-1), '/how-players-age.html?x=1&list=reb10&end=old#records');
  assert.equal(p.el('pa-old').attrs['aria-pressed'], 'true');
  assert.equal(p.el('pa-young').attrs['aria-pressed'], 'false');
});

test('a SuproLeague game says so, a game of this season is marked', async () => {
  const d = data();
  const p = await load({ [FILE]: d }, {}, '?list=pts20');
  assert.match(p.body, /2000-01 SuproLeague/);
  d.lists.play.young[0].s = d.current;
  const q = await load({ [FILE]: d });
  assert.ok(q.body.split('id="pa-rows"')[1].split('</table>')[0].includes('this season'));
});

test('a link to the lists scrolls to them', async () => {
  const p = await load({}, { location: { search: '', hash: '#records', pathname: '/how-players-age.html' } });
  assert.ok(p.el('records').scrolls.length >= 1);
});

test('a narrow chart has fewer seasons under it, so that they stay apart', async () => {
  const stub = plotly();
  await load({}, stub.extra);   // the stand-in boxes have no width: taken as a phone's
  const avg = stub.drawn[0];
  assert.deepEqual(avg.layout.xaxis.tickvals, ['1991-92', '2007-08', '2023-24']);
  assert.deepEqual(avg.layout.xaxis.ticktext, avg.layout.xaxis.tickvals);
});
