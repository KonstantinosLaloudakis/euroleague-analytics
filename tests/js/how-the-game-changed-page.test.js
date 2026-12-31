const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');

const SPEC = { page: 'how-the-game-changed.html', body: 'gc-body' };
const data = () => json('league_history.json');
const FILE = 'league_history.json';

const plotly = () => {
  const drawn = [];
  return { drawn, extra: { Plotly: { newPlot: (el, traces, layout) => drawn.push({ el, traces, layout }), react() {} } } };
};
const load = async (files, extra) => {
  const p = await open(SPEC, '', files, extra);
  await new Promise(r => setImmediate(r));   // charts wait for Plotly
  return p;
};

test('the real file: the texts, the table and nine charts', async () => {
  const stub = plotly(), d = data(), p = await load({}, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 9);
  for (const chart of stub.drawn) assert.equal(chart.el.hidden, false);
  assert.ok(p.body.includes(d.lede));
  for (const part of Object.values(d.parts)) assert.ok(p.body.includes(part.title) && p.body.includes(part.text), part.title);
  assert.equal((p.body.match(/role="img" aria-label="[^"]+"/g) || []).length, 9);
  assert.ok(p.body.includes('League averages by season'));
  assert.ok(p.body.includes('Regular season and Top 16. Per team a game unless the column says otherwise.'));
  if (d.current) assert.match(p.body, new RegExp(seasonLabel(d.current) + '(</a>)? <span class="gc-sofar">so far</span>'));   // none in summer
  assert.ok(p.body.includes('<a class="season-link" href="seasons.html?season=2000">2000-01</a>'));
  assert.ok(p.body.includes('Teams and playoffs: <a href="pace.html">Pace</a>'));
  assert.ok(p.body.includes('about.html#how-the-game-changed'));
  for (const note of ['2000-01: many of Europe&#39;s top clubs', '2019-20 was stopped in March 2020', 'The play-in, playoffs and Final Four are left out: they are usually slower, and not every team plays them.']) {
    assert.ok(p.body.includes(note) || p.body.includes(note.replace('&#39;', '&rsquo;')), note);
  }
});

test('without Plotly the texts and the table are there and nothing is thrown', async () => {
  const p = await load();
  assert.deepEqual(p.errors, []);
  assert.ok(p.body.includes(data().parts.stars.text));
  assert.ok(p.body.includes('<table'));
  assert.equal((p.body.match(/<figure class="gc-figure" id="gc-fig-\w+" hidden>/g) || []).length, 9);
});

test('a file that does not load', async () => {
  const p = await load({ [FILE]: null });
  assert.ok(p.body.includes('Couldn&#39;t load the data'), p.body);
});

test('texts from the file are escaped', async () => {
  const d = data();
  d.parts.threes.title = '<b>bold</b>';
  d.lede = '<i>x</i>';
  d.parts.assists.note = '<img src=x>';
  const p = await load({ [FILE]: d });
  assert.ok(p.body.includes('&lt;b&gt;bold&lt;/b&gt;') && p.body.includes('&lt;i&gt;x&lt;/i&gt;') && p.body.includes('&lt;img'));
  assert.ok(!p.body.includes('<b>bold') && !p.body.includes('<img src=x'));
});

test('no season being played: no "so far" anywhere', async () => {
  const d = data(), stub = plotly();
  d.rows = d.rows.filter(r => r.s !== d.current);
  d.current = null;
  const p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.ok(!p.body.includes('so far'));
  assert.ok(!JSON.stringify(stub.drawn.map(c => [c.traces, c.layout])).includes('so far'));
});

test('table cells are escaped and the season heads its row', async () => {
  const d = data();
  d.rows[0].gp = '<img src=y>';
  const p = await load({ [FILE]: d });
  assert.ok(p.body.includes('&lt;img src=y&gt;') && !p.body.includes('<img src=y'));
  assert.equal((p.body.match(/<th scope="row" class="sticky-col">/g) || []).length, d.rows.length);
});

const BUTTONS = ['threes', 'scoring', 'pace', 'shooting', 'line', 'assists', 'stars'];
const shown = p => BUTTONS.filter(k => p.el('sc-' + k) && !p.el('sc-' + k).hidden);

test('a button under every finding, once the charts are drawn', async () => {
  const d = data(), without = await load();
  assert.deepEqual(shown(without), []);
  const p = await load({}, plotly().extra);
  assert.deepEqual(shown(p), BUTTONS);
  for (const key of BUTTONS) {
    const html = p.body.split('aria-labelledby="gc-h-' + key + '"')[1].split('</section>')[0];
    assert.ok(html.includes('id="sc-' + key + '" aria-label="Download image: ' + d.parts[key].title + '"'), key);
    assert.ok(html.trimEnd().endsWith('Download image</button>'), key);
    assert.equal(p.el('sc-' + key).listeners.click.length, 1, key);
  }
});

test('a finding that is missing has no part and no button', async () => {
  const d = data(), stub = plotly();
  d.parts.shooting = null;
  const p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.ok(!p.body.includes('gc-h-shooting'));
  assert.equal(stub.drawn.length, 6);
  assert.deepEqual(shown(p), BUTTONS.filter(k => k !== 'shooting'));
});
