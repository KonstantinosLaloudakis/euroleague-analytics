const test = require('node:test');
const assert = require('node:assert');
const S = require('../../docs/share-card.js');

const BG = '#0f1117';

/* A canvas that records what is drawn. A character is half the font size wide, as measureText gives it. */
function mockCanvas() {
  const log = [];
  const size = () => Number((/(\d+)px/.exec(ctx.font) || [0, 10])[1]);
  const ctx = new Proxy({ font: '10px sans-serif' }, {
    get(t, k) {
      if (k in t) return t[k];
      if (k === 'measureText') return s => ({ width: 0.5 * size() * String(s).length });
      return (...args) => { log.push({ op: k, args, font: t.font, fill: t.fillStyle, stroke: t.strokeStyle, align: t.textAlign }); };
    },
  });
  const canvas = { width: 0, height: 0, getContext: () => ctx };
  const ops = op => log.filter(e => e.op === op);
  const texts = () => ops('fillText').map(e => ({ text: String(e.args[0]), x: e.args[1], y: e.args[2], font: e.font, fill: e.fill, align: e.align }));
  return { canvas, ctx, log, ops, texts };
}

/* Plotly.toImage and the Image that loads what it gives. */
function mockPlotly() {
  const calls = [];
  return { calls, toImage: (figure, opts) => { calls.push({ figure, opts }); return Promise.resolve('data:image/png;base64,x'); } };
}
function withImage(t, ok = true) {
  global.Image = class {
    constructor() { this.width = 100; this.height = 100; }
    set src(v) { this.url = v; queueMicrotask(() => (ok ? this.onload() : this.onerror())); }
  };
  t.after(() => { delete global.Image; });
}

const rows = n => Array.from({ length: n }, (_, i) =>
  ({ label: 'Club ' + (i + 1), sub: (80 + i) + ' home games', text: '+1.0 ±2.0', dot: 0.6, from: 0.4, to: 0.8, zero: 0.5 }));
const plots = n => Array.from({ length: n }, (_, i) => ({ label: 'Chart number ' + (i + 1),
  spec: (width, height) => ({ data: [{ y: [i] }], layout: { width, height, margin: { t: 8 } } }) }));
const card = extra => Object.assign({ page: 'Home Court', title: 'Home is worth about 4 points',
  text: 'Since 2000-01 home teams have won 63% of their games, by 3.9 points a game on average. In the 1990s it was 5.1 points.',
  note: 'The thin line through a dot shows how far luck could have moved the figure.', fiba: true }, extra);
const UPDATED = '2026-12-31T07:54:22Z';

test('wrap keeps every word and no line is wider than asked', () => {
  const m = s => s.length * 10, lines = S.wrap(m, 'Home teams have won 63% of their games', 120);
  assert.strictEqual(lines.join(' '), 'Home teams have won 63% of their games');
  assert.ok(lines.length > 1);
  assert.ok(lines.every(l => m(l) <= 120));
});

test('wrap: a word longer than the width has its own line', () => {
  assert.deepStrictEqual(S.wrap(s => s.length, 'a bbbbbbbbbb c', 5), ['a', 'bbbbbbbbbb', 'c']);
  assert.deepStrictEqual(S.wrap(s => s.length, '', 5), []);
});

test('source line', () => {
  assert.strictEqual(S.sourceText(true, '2026-12-31T07:54:22Z'), 'Data: euroleague.net and FIBA, 31 December 2026');
  assert.strictEqual(S.sourceText(false, '2027-01-01T00:30:00Z'), 'Data: euroleague.net, 1 January 2027');
  assert.strictEqual(S.sourceText(false, null), 'Data: euroleague.net');
  assert.strictEqual(S.sourceText(false, 'soon'), 'Data: euroleague.net');
});

test('file name', () => {
  assert.strictEqual(S.fileName('Mirotić', 'career'), 'mirotic-career.png');
  assert.strictEqual(S.fileName('Home Court', 'Who’s best at home?'), 'home-court-who-s-best-at-home.png');
  assert.strictEqual(S.fileName('', 'career'), 'career.png');
});

test('a finding says its page, title, sentence, note, source and address', async () => {
  const { canvas, texts } = mockCanvas();
  const c = card({ groups: [{ label: 'Points by kind of shot', rows: [{ label: 'Threes', text: '+0.9 ±0.3', share: 0.5 }] }] });
  await S.drawFinding(canvas, c, { updated: UPDATED });
  assert.deepStrictEqual([canvas.width, canvas.height], [1200, 1350]);
  const said = texts().map(e => e.text).join(' ');
  for (const part of ['HOME COURT', c.title, c.text, c.note, 'Points by kind of shot', 'Threes', '+0.9 ±0.3',
    'EuroLeague Analytics', 'konstantinoslaloudakis.github.io/euroleague-analytics',
    'Data: euroleague.net and FIBA, 31 December 2026']) assert.ok(said.includes(part), part);
});

test('the title shrinks before it takes a third line, never under 44 px', async () => {
  const title = async words => {
    const { canvas, texts } = mockCanvas();
    await S.drawFinding(canvas, card({ title: Array(words).fill('word').join(' '), groups: [] }), {});
    return texts().filter(e => e.text.startsWith('word'));
  };
  const size = e => Number(/(\d+)px/.exec(e.font)[1]);
  const short = await title(5), long = await title(17), huge = await title(40);
  assert.deepStrictEqual([short.length, size(short[0])], [1, 64]);
  assert.strictEqual(long.length, 2);
  assert.ok(size(long[0]) < 64 && size(long[0]) >= 44, long[0].font);
  assert.ok(huge.length >= 3);
  assert.strictEqual(size(huge[0]), 44);
});

test('more than 12 rows go in two columns, in the order given', async () => {
  const { canvas, texts } = mockCanvas();
  await S.drawFinding(canvas, card({ groups: [{ label: 'Clubs', rows: rows(29) }] }), {});
  const labels = texts().filter(e => /^Club \d+$/.test(e.text));
  assert.deepStrictEqual(labels.map(e => e.text), rows(29).map(r => r.label));
  assert.ok(labels[15].x > labels[0].x);
  assert.strictEqual(labels[14].x, labels[0].x);
  assert.strictEqual(labels[15].y, labels[0].y);
});

test('12 rows stay in one column, 13 go in two', async () => {
  const columns = async n => {
    const { canvas, texts } = mockCanvas();
    await S.drawFinding(canvas, card({ groups: [{ rows: rows(n) }] }), {});
    return new Set(texts().filter(e => /^Club \d+$/.test(e.text)).map(e => e.x)).size;
  };
  assert.deepStrictEqual([await columns(12), await columns(13)], [1, 2]);
});

test('rows are at most 96 px apart', async () => {
  const { canvas, texts } = mockCanvas();
  await S.drawFinding(canvas, card({ groups: [{ rows: rows(3) }] }), {});
  const labels = texts().filter(e => /^Club \d+$/.test(e.text));
  assert.strictEqual(labels[1].y - labels[0].y, 96);
});

test('a long text without a bar or a dot leaves the label its room', async () => {
  for (const n of [1, 13]) {   // one column, two columns
    const { canvas, ops } = mockCanvas();
    const list = Array.from({ length: n }, () => ({ label: 'Label', text: 'very long words '.repeat(12).trim() }));
    await S.drawFinding(canvas, card({ groups: [{ rows: list }] }), {});
    const [label, text] = ['Label', list[0].text].map(said => ops('fillText').find(e => e.args[0] === said));
    const [, labelX, , labelMax] = label.args, [, right, , textMax] = text.args;
    assert.ok(labelMax >= (right - labelX) * 0.3, 'label ' + labelMax);
    assert.ok(labelX + labelMax < right - textMax, 'they do not overlap');
  }
});

test('the fonts are asked for the letters of the card', async t => {
  const calls = [];
  global.document = { fonts: { load: (font, text) => { calls.push({ font, text }); return Promise.resolve([]); } } };
  t.after(() => { delete global.document; });
  await S.drawFinding(mockCanvas().canvas, card({ title: 'Šiškauskas', groups: [{ label: 'Peña', rows: [{ label: 'Dončić', text: '1' }] }] }), {});
  assert.ok(calls.length >= 4);
  for (const { font, text } of calls) for (const word of ['Šiškauskas', 'Peña', 'Dončić']) assert.ok(text.includes(word), font + ' ' + word);
});

test('a row label too long for its place takes two lines instead of being squeezed', async () => {
  const { canvas, texts } = mockCanvas();
  const label = '2016-17 to 2019-20 and 2022-23 to 2025-26';
  await S.drawFinding(canvas, card({ groups: [{ rows: [{ label, text: '63% ±2', dot: 0.9, from: 0.8, to: 1, zero: 0 }] }] }), {});
  const all = texts(), at = all.findIndex(e => e.text.startsWith('2016-17'));
  const [first, second] = all.slice(at, at + 2);
  assert.strictEqual(first.text + ' ' + second.text, label);
  assert.ok(second.y > first.y && second.x === first.x);
});

test('a row draws a bar, a dot with its range, or only its text', async () => {
  const one = async row => {
    const m = mockCanvas();
    await S.drawFinding(m.canvas, card({ groups: [{ rows: [Object.assign({ label: 'L', text: 'T' }, row)] }] }), {});
    return m;
  };
  const paints = (m, colour) => m.log.filter(e => (e.op === 'fill' || e.op === 'fillRect') && e.fill === colour).length;
  const arcs = m => m.ops('arc').length;

  const bar = await one({ share: 0.5 }), gain = await one({ share: 0.5, gain: true });
  // the stripe at the top is the only other thing in the accent colour
  assert.deepStrictEqual([paints(bar, '#a855f7'), paints(bar, '#c084fc'), arcs(bar)], [2, 0, 0]);
  assert.deepStrictEqual([paints(gain, '#a855f7'), paints(gain, '#c084fc')], [1, 1]);

  const dot = await one({ dot: 0.75, from: 0.5, to: 1, zero: 0.5 });
  assert.strictEqual(arcs(dot), 1);
  const range = dot.ops('fillRect').find(e => e.fill === '#c084fc');
  const [zeroX] = dot.ops('fillRect').find(e => e.fill === '#9ca3af').args;
  assert.ok(Math.abs(range.args[0] - (zeroX + 1)) < 1e-9, 'the range starts at zero');
  assert.ok(dot.ops('arc')[0].args[0] > zeroX);

  const none = await one({ dot: null, from: null, to: null, zero: null });
  assert.deepStrictEqual([arcs(none), paints(none, '#c084fc'), paints(none, '#a855f7')], [0, 0, 1]);
});

test('charts are drawn at twice their CSS size on the dark background', async t => {
  withImage(t);
  const { canvas, ops } = mockCanvas(), plotly = mockPlotly();
  const list = plots(3);
  await S.drawFinding(canvas, card({ plots: list }), { plotly });
  assert.strictEqual(plotly.calls.length, 3);
  const drawn = ops('drawImage');
  assert.strictEqual(drawn.length, 3);
  plotly.calls.forEach(({ figure, opts }, i) => {
    const [, x, y, w, h] = drawn[i].args;
    assert.deepStrictEqual([x, w, opts.width, opts.scale, opts.format], [60, 1080, 540, 2, 'png']);
    assert.strictEqual(h, opts.height * 2);
    assert.deepStrictEqual([figure.layout.width, figure.layout.height], [540, opts.height]);
    assert.deepStrictEqual([figure.layout.paper_bgcolor, figure.layout.plot_bgcolor], [BG, BG]);
    assert.deepStrictEqual(figure.layout.margin, { t: 8 });
    if (i) assert.ok(y >= drawn[i - 1].args[2] + drawn[i - 1].args[4], 'charts do not overlap');
  });
});

test('a card with charts fails without Plotly or without the chart picture', async t => {
  await assert.rejects(S.drawFinding(mockCanvas().canvas, card({ plots: plots(1) }), {}));
  withImage(t, false);
  await assert.rejects(S.drawFinding(mockCanvas().canvas, card({ plots: plots(1) }), { plotly: mockPlotly() }));
});

test('no text below the footer line or above y = 40, with 3 plots, 29 rows, 2 groups of 4', async t => {
  withImage(t);
  const long = card({ title: 'The best years of a player are about twenty four to twenty nine',
    text: 'At these ages a player loses less than a minute a game, 5% of his points per minute and half a point of impact against age 27. At 31 he plays 2.5 minutes less than at 27; at 35, 7.8 less.',
    note: 'The falls look steeper than they are: players who just had a good year are more likely to get another season. The band is the range that luck alone gives.' });
  const cases = [{ plots: plots(3) }, { groups: [{ label: 'Clubs', rows: rows(29) }] },
    { groups: [{ label: 'First', rows: rows(4) }, { label: 'Second', rows: rows(4) }] }];
  for (const extra of cases) {
    const { canvas, texts, ops } = mockCanvas();
    await S.drawFinding(canvas, Object.assign({}, long, extra), { plotly: mockPlotly(), updated: UPDATED });
    const all = texts(), footer = all.findIndex(e => e.text === 'EuroLeague Analytics');
    const body = all.slice(0, footer), note = body.filter(e => long.note.includes(e.text) && e.fill === '#9ca3af');
    assert.ok(all.every(e => e.y >= 40 && e.y <= 1340));
    assert.ok(body.every(e => e.y <= 1250), 'above the rule of the footer');
    assert.ok(note.length >= 2);
    const above = body.filter(e => !note.includes(e));
    assert.ok(above.every(e => e.y < note[0].y - 22), 'above the note');
    for (const e of ops('drawImage')) assert.ok(e.args[2] + e.args[4] <= note[0].y - 22);
  }
});

test('drawLogo: a light tile with the logo fitted inside, whatever its shape', () => {
  const { ctx, log, ops } = mockCanvas();
  S.drawLogo(ctx, { width: 200, height: 100 }, 'ASV', 10, 20, 100);
  const tile = log.findIndex(e => e.op === 'fill' && e.fill === '#f0f0f5');
  assert.ok(tile >= 0 && tile < log.findIndex(e => e.op === 'drawImage'));
  const [, x, y, w, h] = ops('drawImage')[0].args;
  assert.strictEqual(w, h * 2);
  assert.ok(x > 10 && y > 20 && x + w < 110 && y + h < 120);
  assert.strictEqual(x - 10, 110 - (x + w));
  assert.strictEqual(y - 20, 120 - (y + h));
});

test('drawLogo: without a picture the coloured badge with the code', t => {
  global.getTeamColor = () => '#123456';
  global.teamOnColor = () => '#ffffff';
  t.after(() => { delete global.getTeamColor; delete global.teamOnColor; });
  const { ctx, log, ops, texts } = mockCanvas();
  S.drawLogo(ctx, null, 'UKS', 10, 20, 100);
  assert.strictEqual(ops('drawImage').length, 0);
  assert.ok(log.some(e => e.op === 'fill' && e.fill === '#123456'));
  assert.deepStrictEqual([texts()[0].text, texts()[0].fill, texts()[0].x], ['UKS', '#ffffff', 60]);
});

test('loadLogo: the file of the club; null without one or when it fails', async t => {
  withImage(t);
  global.window = { TeamLogos: { has: c => c !== 'UKS' } };
  t.after(() => { delete global.window; });
  assert.strictEqual((await S.loadLogo('PAN')).url, 'logos/PAN.png');
  assert.strictEqual(await S.loadLogo('UKS'), null);
  withImage(t, false);
  assert.strictEqual(await S.loadLogo('PAN'), null);
});

test('buttonHtml', () => {
  assert.strictEqual(S.buttonHtml('card-worth', 'Home is worth "4"', false),
    '<button type="button" class="share-btn" id="card-worth" aria-label="Download image: Home is worth &quot;4&quot;">Download image</button>');
  assert.ok(S.buttonHtml('a', 'b', true).includes(' hidden>'));
});

/* setTimeout and clearTimeout that run only when tick() is called. */
function fakeClock(t) {
  const { setTimeout: set, clearTimeout: clear } = global;
  t.after(() => { Object.assign(global, { setTimeout: set, clearTimeout: clear }); });
  const due = new Map();
  let now = 0, id = 0;
  global.setTimeout = (fn, ms) => { due.set(++id, { fn, at: now + ms }); return id; };
  global.clearTimeout = key => { due.delete(key); };
  return { tick(ms) {
    now += ms;
    for (const [key, x] of due) if (x.at <= now) { due.delete(key); x.fn(); }
  } };
}

/* A button, and the page around it that takes the downloaded file. */
function wired(t, make) {
  const files = [];
  global.document = { createElement: () => ({ click() { files.push(this.download); }, remove() {} }), body: { appendChild() {} } };
  const { createObjectURL, revokeObjectURL } = URL;
  URL.createObjectURL = () => 'blob:x';
  URL.revokeObjectURL = () => {};
  t.after(() => { delete global.document; Object.assign(URL, { createObjectURL, revokeObjectURL }); });
  const clock = fakeClock(t);
  let click;
  const attrs = { 'aria-label': 'Download image: A career' };
  const button = { textContent: 'Download image', addEventListener: (type, fn) => { if (type === 'click') click = fn; },
    getAttribute: name => attrs[name], setAttribute: (name, value) => { attrs[name] = value; } };
  S.wire(button, make, 'a.png');
  return { button, files, clock, tap: () => click() };
}
const picture = { toBlob: done => done({}) };
const settle = () => new Promise(r => setImmediate(r));

test('wire: two taps make one file; the next tap makes another', async t => {
  let made = 0, finish;
  const { files, tap } = wired(t, () => { made++; return new Promise(r => { finish = r; }); });
  tap(); tap();
  await settle();
  assert.strictEqual(made, 1);
  finish(picture);
  await settle();
  assert.deepStrictEqual(files, ['a.png']);
  tap();
  await settle();
  assert.strictEqual(made, 2);
});

test('wire: a failure shows the message for 2 seconds, then the label again', async t => {
  let fail = true, finish;
  const make = () => (fail ? Promise.reject(new Error('no')) : new Promise(r => { finish = r; }));
  const { button, files, clock, tap } = wired(t, make);
  tap();
  await settle();
  assert.strictEqual(button.textContent, "Couldn't create image");
  clock.tick(1999);
  assert.strictEqual(button.textContent, "Couldn't create image");
  clock.tick(1);
  assert.strictEqual(button.textContent, 'Download image');

  tap();
  await settle();
  clock.tick(1000);
  fail = false;
  tap();   // again while the message shows: the label is back at once
  await settle();
  assert.strictEqual(button.textContent, 'Download image');
  finish(picture);
  await settle();
  assert.deepStrictEqual(files, ['a.png']);
});

test('wire: a tap while the file is still being encoded makes no second file', async t => {
  let made = 0, encoded;
  const slow = { toBlob: done => { encoded = done; } };
  const { files, tap } = wired(t, () => { made++; return Promise.resolve(slow); });
  tap();
  await settle();
  tap();
  await settle();
  assert.deepStrictEqual([made, files.length], [1, 0]);
  encoded({});
  await settle();
  assert.deepStrictEqual(files, ['a.png']);
  tap();
  await settle();
  assert.strictEqual(made, 2);
});

test('wire: a picture that cannot be encoded shows the message', async t => {
  const { button, files, tap } = wired(t, () => Promise.resolve({ toBlob: done => done(null) }));
  tap();
  await settle();
  assert.strictEqual(button.textContent, "Couldn't create image");
  assert.deepStrictEqual(files, []);
});

test('updatedDay: null for a failed request and for a file without a date', async t => {
  const real = global.fetch;
  t.after(() => { global.fetch = real; });
  const answer = (ok, body) => { global.fetch = url => { assert.strictEqual(url, 'data/current/updated.json'); return Promise.resolve({ ok, json: () => Promise.resolve(body) }); }; };
  answer(true, { updated: UPDATED, round: 20 });
  assert.strictEqual(await S.updatedDay(), UPDATED);
  for (const [ok, body] of [[false, {}], [true, {}], [true, null], [true, { updated: 'soon' }]]) {
    answer(ok, body);
    assert.strictEqual(await S.updatedDay(), null);
  }
  global.fetch = () => Promise.reject(new Error('offline'));
  assert.strictEqual(await S.updatedDay(), null);
});

// ---------- A career ----------

const season = (year, team, ppg, comp) => Object.assign({ season: year + '-' + String((year + 1) % 100).padStart(2, '0'),
  season_code: 'E' + year, team_code: team, ppg }, comp ? { comp } : {});
const AVERAGES = { gp: 291, ppg: 8.7, rpg: 3.4, apg: 4.4, spg: 1.5, bpg: 0.4 };
/* A player as in data/careers: the seasons newest first. */
const player = (seasons, career = AVERAGES) => ({ name: 'TEST, PLAYER', seasons: seasons.slice().reverse(), career });
const model = (p, extra) => S.careerModel(p, Object.assign({ name: 'Player Test', honours: [], early: '', current: 'E2026' }, extra));
const honour = (label, seasons, extra) => Object.assign({ label, seasons, one: [] }, extra);

test('career: name, and the seasons counted from the first to the last', () => {
  const years = [2000, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015];
  const long = model(player(years.map(y => season(y, 'PAN', 8))));
  assert.strictEqual(long.name, 'Player Test');
  assert.strictEqual(long.span, '13 seasons, 2000-01 to 2015-16');
  assert.strictEqual(model(player([season(1998, 'VIR', 8)])).span, '1 season, 1998-99');
  // one season played in two competitions is one season
  assert.strictEqual(model(player([season(2000, 'BUD', 8), season(2000, 'PAR', 6, 'S')])).span, '1 season, 2000-01');
});

test('career: clubs in the order he joined them, each once', () => {
  const p = player([season(2010, 'PAM', 1), season(2014, 'CSK', 1), season(2019, 'ULK', 1), season(2022, 'ASV', 1),
    season(2025, 'ASV;ULK', 1)]);
  assert.deepStrictEqual(model(p).clubs, ['PAM', 'CSK', 'ULK', 'ASV']);
  assert.deepStrictEqual(model(player([season(2010, 'BAS;MIL', 1)])).clubs, ['BAS', 'MIL']);
  assert.deepStrictEqual(model(player([season(2001, 'BAS/MIL', 1)])).clubs, ['BAS', 'MIL']);
});

test('career: games and averages; a figure that is missing has no tile', () => {
  assert.deepStrictEqual(model(player([season(2010, 'PAN', 8.7)])).tiles,
    [['291', 'games'], ['8.7', 'points'], ['3.4', 'rebounds'], ['4.4', 'assists'], ['1.5', 'steals'], ['0.4', 'blocks']]);
  const none = model(player([season(1996, 'NIO', 4.5)], { gp: 1, ppg: 4, rpg: 0, apg: null, spg: 1, bpg: null }));
  assert.deepStrictEqual(none.tiles, [['1', 'game'], ['4.0', 'points'], ['0.0', 'rebounds'], ['1.0', 'steals']]);
});

test('career: awards with their seasons, said as on the page', () => {
  const { honours } = model(player([season(2010, 'PAN', 8)]), { honours: [
    honour('Best Defender', [2004, 2005], { one: [2005] }), honour('MVP', [2010]),
    honour('Champion', [2000, 2006], { comps: { 2000: 'S' } })] });
  assert.deepStrictEqual(honours, [
    { label: '2× Best Defender', seasons: '2004-05, 2005-06 (one source)' },
    { label: 'MVP', seasons: '2010-11' },
    { label: '2× Champion', seasons: '2000-01 SuproLeague, 2006-07' }]);
});

test('career: a bar a season, oldest first, the best finished one marked and the season being played apart', () => {
  const p = player([season(2000, 'IRA', 2.2), season(2024, 'PAN', 12), season(2025, 'PAN', 12), season(2026, 'PAN', 30)]);
  assert.deepStrictEqual(model(p).bars, [
    { label: "'01", v: 2.2, now: false, best: false },
    { label: "'25", v: 12, now: false, best: true },
    { label: "'26", v: 12, now: false, best: false },
    { label: 'so far', v: 30, now: true, best: false }]);
  assert.deepStrictEqual(model(player([season(2026, 'PAN', 30)])).bars, [{ label: 'so far', v: 30, now: true, best: false }]);
});

test('career: a season without a points average keeps its label and is never the best', () => {
  const bars = model(player([season(1997, 'BAR', null), season(1998, 'BAR', 0), season(1999, 'BAR', 0)])).bars;
  assert.deepStrictEqual(bars, [{ label: "'98", v: null, now: false, best: false }, { label: "'99", v: 0, now: false, best: true },
    { label: "'00", v: 0, now: false, best: false }]);
});

test('career: no best season without two finished ones to compare', () => {
  const gold = (seasons, extra) => model(player(seasons), extra).bars.filter(b => b.best).length;
  assert.strictEqual(gold([season(2024, 'PAN', 8)]), 0);
  assert.strictEqual(gold([season(2025, 'PAN', 8), season(2026, 'PAN', 12)]), 0);
  assert.strictEqual(gold([season(2024, 'PAN', null), season(2025, 'PAN', 8)]), 0);
  assert.strictEqual(gold([season(2024, 'PAN', 8), season(2025, 'PAN', 9)]), 1);
});

test('career: while the season being played is unknown, no season is the best', () => {
  const p = player([season(2024, 'PAN', 8), season(2025, 'PAN', 9), season(2026, 'PAN', 30)]);
  assert.ok(model(p, { current: null }).bars.every(b => !b.best && !b.now));
});

test('career: a season of two competitions has two bars', () => {
  const p = player([season(1999, 'BUD', 11.9), season(2000, 'BUD', 10), season(2000, 'PAR', 6, 'S')]);
  assert.deepStrictEqual(model(p).bars.map(b => b.label), ["'00", "'01", "'01 S"]);
});

test('career: the notes on what is included, and whether FIBA is a source', () => {
  const early = 'Awards since 2000-01, titles since 2000-01';
  const plain = model(player([season(2010, 'PAN', 8)]));
  assert.deepStrictEqual([plain.note, plain.fiba], ['', false]);
  assert.deepStrictEqual([model(player([season(2001, 'PAN', 8)]), { early }).note], [early]);
  const old = model(player([season(1999, 'BAR', 8), season(2001, 'BAR', 8)]), { early });
  assert.strictEqual(old.note, 'Includes FIBA’s seasons, 1991-92 to 1999-2000. ' + early);
  assert.strictEqual(old.fiba, true);
  const supro = model(player([season(2000, 'IRA', 8, 'S')]));
  assert.deepStrictEqual([supro.note, supro.fiba], ['Includes the SuproLeague, 2000-01.', true]);
});

/* The boxes drawn with roundRect or strokes of one: { x, y, w, h, fill, stroke } in the order painted. */
function boxes(log) {
  const found = [];
  let box = null, arcs = 0;
  for (const e of log) {
    if (e.op === 'beginPath') { box = null; arcs = 0; } else if (e.op === 'moveTo') box = { y: e.args[1] };
    else if (e.op === 'arcTo' && box) {
      const [x1, y1, , , r] = e.args;
      if (arcs === 0) box.right = x1;
      if (arcs === 1) box.bottom = y1;
      if (arcs === 2) Object.assign(box, { x: x1, w: box.right - x1, h: box.bottom - box.y, r });
      arcs++;
    } else if ((e.op === 'fill' || e.op === 'stroke') && box && arcs === 4) {
      found.push(Object.assign({}, box, e.op === 'fill' ? { fill: e.fill } : { stroke: e.stroke }));
    }
  }
  return found;
}

const BARS = ['#a855f7', '#f59e0b'];
const picture8 = { width: 100, height: 100 };
const EIGHT = ['NTR', 'BAR', 'IST', 'TEL', 'PAN', 'MUN', 'MIL', 'ASV'];
const SIX = ['MVP', 'Final Four MVP', 'All-EuroLeague First Team', 'All-EuroLeague Second Team', 'Top Scorer', 'Champion'];

async function drawnCareer({ clubs = ['PAN'], awards = [], name = 'Player Test', years = [2024, 2025], p, early = '' } = {}) {
  const m = mockCanvas(), asked = [];
  const seasons = years.map((y, i) => season(y, clubs.join(';'), 5 + i));
  const career = S.careerModel(p || player(seasons), { name, early, current: 'E2026',
    honours: awards.map(a => honour(a, [2015, 2016])) });
  await S.drawCareer(m.canvas, career, { updated: UPDATED, logo: code => { asked.push(code); return Promise.resolve(picture8); } });
  const all = m.texts(), painted = boxes(m.log);
  const said = text => all.find(e => e.text === text);
  return Object.assign(m, { model: career, asked, all, said, painted,
    tiles: painted.filter(b => b.fill === '#252630'), bars: painted.filter(b => b.stroke === '#a855f7' || (BARS.includes(b.fill) && b.y > 300)),
    logos: painted.filter(b => b.fill === '#f0f0f5') });
}

test('drawCareer says the name, seasons, figures, awards, notes, source and address', async () => {
  const d = await drawnCareer({ awards: ['MVP'], years: [1999, 2015], early: 'Awards since 2000-01, titles since 2000-01' });
  assert.deepStrictEqual([d.canvas.width, d.canvas.height], [1200, 1350]);
  const said = d.all.map(e => e.text).join(' ');
  for (const part of ['CAREER IN THE EUROLEAGUE', 'Player Test', '2 seasons, 1999-00 to 2015-16', 'Career averages a game',
    '291', 'games', '8.7', 'points', 'blocks', '2× MVP', '2015-16, 2016-17', 'Points a game by season', "'00", "'16", '5.0', '6.0',
    'Includes FIBA’s seasons, 1991-92 to 1999-2000.', 'titles since 2000-01', 'EuroLeague Analytics',
    'konstantinoslaloudakis.github.io/euroleague-analytics', 'Data: euroleague.net and FIBA, 31 December 2026'])
    assert.ok(said.includes(part), part);
  assert.strictEqual(d.said('2× MVP').fill, '#f59e0b');
});

test('drawCareer: a name of 36 letters is at most 1080 px wide', async () => {
  const name = 'Alexey Martins Rodrigues Carvalhoooo';
  assert.strictEqual(name.length, 36);
  const d = await drawnCareer({ name });
  const size = Number(/(\d+)px/.exec(d.said(name).font)[1]);
  assert.ok(0.5 * size * name.length <= 1080, d.said(name).font);
  const short = await drawnCareer({ name: 'Nando De Colo' });
  assert.ok(/800 76px/.test(short.said('Nando De Colo').font));
});

test('drawCareer: the logos of the clubs in the order joined, inside the margins', async () => {
  const d = await drawnCareer({ clubs: EIGHT });
  assert.deepStrictEqual(d.asked, EIGHT);
  assert.strictEqual(d.logos.length, 8);
  assert.ok(d.logos.every((b, i) => b.x >= 60 && b.x + b.w <= 1140 && (!i || b.x >= d.logos[i - 1].x + d.logos[i - 1].w)));
  const many = await drawnCareer({ clubs: EIGHT.concat('OLY', 'PAM', 'ULK', 'CSK') });
  assert.ok(many.logos.length === 12 && many.logos.every(b => b.x + b.w <= 1140));
});

test('drawCareer: the heading of the averages is above the tiles and touches nothing', async () => {
  const d = await drawnCareer({ clubs: EIGHT });
  const label = d.said('Career averages a game');
  assert.ok(label.y - 24 >= Math.max(...d.logos.map(b => b.y + b.h)) + 10, 'clear of the logos');
  assert.ok(label.y + 8 <= Math.min(...d.tiles.map(b => b.y)), 'clear of the tiles');
  assert.strictEqual(d.tiles.length, 6);
  assert.ok(d.tiles.every(b => b.x >= 60 && b.x + b.w <= 1140 + 1e-9));
});

test('drawCareer: 8 clubs and 6 awards stay above the chart, the chart above the notes', async () => {
  const d = await drawnCareer({ clubs: EIGHT, awards: SIX, years: [1999, 2000, 2015],
    early: 'Awards since 2000-01, titles since 2000-01' });
  const heading = d.said('Points a game by season');
  const awards = SIX.map(a => d.said('2× ' + a));
  assert.strictEqual(awards[1].y - awards[0].y, 44);
  assert.ok(awards[0].y - 28 >= Math.max(...d.tiles.map(b => b.y + b.h)));
  assert.ok(Math.max(...awards.map(e => e.y)) + 8 <= heading.y - 24);
  assert.strictEqual(d.bars.length, 3);
  assert.ok(Math.min(...d.bars.map(b => b.y)) - 34 >= heading.y, 'room for the figure over a bar');
  assert.ok(Math.max(...d.bars.map(b => b.h)) >= 150, 'the chart keeps some height');
  const note = d.all.filter(e => e.y > d.said("'00").y && e.y < 1250 && e.fill === '#9ca3af');
  assert.ok(note.length >= 1);
  assert.ok(d.said("'00").y <= note[0].y - 26);
});

test('drawCareer: more than six awards take 34 px a line', async () => {
  const d = await drawnCareer({ awards: SIX.concat('Best Defender', 'Rising Star') });
  assert.strictEqual(d.said('2× Final Four MVP').y - d.said('2× MVP').y, 34);
});

test('drawCareer: a long list of seasons is written smaller, inside the margins', async () => {
  const m = mockCanvas();
  const years = Array.from({ length: 11 }, (_, i) => 2002 + i);
  const career = model(player([season(2002, 'PAN', 8)]), { honours: [honour('MVP', years)] });
  await S.drawCareer(m.canvas, career, { logo: () => Promise.resolve(null) });
  const list = m.ops('fillText').find(e => String(e.args[0]).startsWith('2002-03, '));
  const [text, x, , max] = list.args;
  const size = Number(/(\d+)px/.exec(list.font)[1]);
  assert.ok(x + max <= 1140);
  assert.ok(size < 24 && 0.5 * size * text.length <= max, list.font + ' is not squeezed');
});

test('drawCareer: without awards no gap is left', async () => {
  const years = [2022, 2023, 2024, 2025];
  const without = await drawnCareer({ years }), with1 = await drawnCareer({ years, awards: ['MVP'] });
  const gap = d => d.said('Points a game by season').y - Math.max(...d.tiles.map(b => b.y + b.h));
  assert.ok(gap(without) <= 60, String(gap(without)));
  assert.ok(gap(with1) >= gap(without) + 44);
  const top = d => d.bars[d.bars.length - 1].y;
  assert.ok(top(without) < top(with1), 'the chart takes the room');
});

test('drawCareer: up to 3 bars are at most 300 px high and stay under their heading; from 4 they take the room', async () => {
  const drawn = async (n, extra) => {
    const d = await drawnCareer(Object.assign({ years: Array.from({ length: n }, (_, i) => 2020 + i) }, extra));
    const top = Math.min(...d.bars.map(b => b.y)), bottom = Math.max(...d.bars.map(b => b.y + b.h));
    return { top: top - d.said('Points a game by season').y, height: bottom - top, label: d.said("'21").y - bottom, bottom };
  };
  const [one, three, four] = [await drawn(1), await drawn(3), await drawn(4)];
  for (const d of [one, three]) assert.ok(Math.abs(d.height - 300) < 1e-9, String(d.height));
  assert.ok(four.height > 450, String(four.height));
  for (const d of [one, three]) assert.ok(Math.abs(d.top - four.top) < 1e-9, 'right under the heading');
  assert.deepStrictEqual([one.label, three.label], [four.label, four.label]);
  assert.ok(one.bottom < four.bottom - 150, 'the empty room is at the bottom');
  // where the awards leave less than that, the bars have what there is
  const full = await drawn(3, { clubs: EIGHT, awards: SIX });
  assert.ok(full.height < 300 && full.bottom <= 1200, String(full.height));
});

test('drawCareer: a single finished season is not gold', async () => {
  for (const years of [[2025], [2025, 2026]]) {
    const d = await drawnCareer({ years });
    assert.ok(d.bars.every(b => (b.fill || b.stroke) === '#a855f7'), years.join());
  }
});

test('drawCareer: the season being played is an outline that says "so far", the best one gold', async () => {
  const d = await drawnCareer({ years: [2024, 2025, 2026] });
  assert.deepStrictEqual(d.bars.map(b => b.fill || b.stroke), ['#a855f7', '#f59e0b', '#a855f7']);
  assert.ok(d.bars[2].stroke && !d.bars[2].fill);
  assert.ok(d.said('so far').x > d.said("'26").x);
});

test('drawCareer: a season without an average has its label and no bar; 20 seasons fit', async () => {
  const gap = await drawnCareer({ p: player([season(2001, 'PAN', 3), season(2002, 'PAN', null), season(2003, 'PAN', 0)]) });
  assert.strictEqual(gap.bars.length, 2);
  assert.ok(gap.said("'03") && !gap.all.some(e => e.text === 'null' || e.text === 'NaN'));
  const d = await drawnCareer({ years: Array.from({ length: 20 }, (_, i) => 2007 + i) });
  assert.strictEqual(d.bars.length, 20);
  assert.ok(d.bars.every((b, i) => b.x >= 60 && b.x + b.w <= 1140 && (!i || b.x >= d.bars[i - 1].x + d.bars[i - 1].w)));
});

test('drawCareer: no heading over an empty chart', async () => {
  const d = await drawnCareer({ p: player([season(2002, 'PAN', null)]) });
  assert.ok(!d.said('Points a game by season'));
});

test('drawCareer: the fonts are asked for the letters of the career', async t => {
  const calls = [];
  global.document = { fonts: { load: (font, text) => { calls.push({ font, text }); return Promise.resolve([]); } } };
  t.after(() => { delete global.document; });
  await drawnCareer({ name: 'Šarūnas Jasikevičius', awards: ['MVP'] });
  assert.ok(calls.some(c => c.font === '700 28px Inter'));
  assert.ok(calls.every(c => c.text.includes('Šarūnas Jasikevičius')));
});

const PARTS = { a: { title: 'A', text: 'Said A.', note: 'Long note.', card: 'Short note.' },
  b: { title: 'B "quoted"', text: 'Said B.', note: 'Note B.' }, c: null, d: { title: 'D', text: 'Said D.', note: null } };
const someRows = [{ label: 'Threes', text: '+0.9', share: 0.5 }];

test('the cards of a page: the words of each finding, its short note first, and what is drawn', () => {
  const plot = [{ label: 'Chart', spec: () => ({}) }];
  const found = S.findingCards('Home Court', PARTS, [['a', true, () => ({ plots: plot })],
    ['b', false, () => ({ groups: [{ label: 'G', rows: someRows }, { label: 'Empty', rows: [] }] })]]);
  assert.deepStrictEqual(found, {
    a: { page: 'Home Court', title: 'A', text: 'Said A.', note: 'Short note.', fiba: true, plots: plot },
    b: { page: 'Home Court', title: 'B "quoted"', text: 'Said B.', note: 'Note B.', fiba: false,
      groups: [{ label: 'G', rows: someRows }] },
  });
});

test('a finding that is missing, or has nothing to draw, has no card', () => {
  const never = () => { throw new Error('the figures of a missing finding were asked for'); };
  const found = S.findingCards('Home Court', PARTS, [['c', false, never], ['e', false, never],
    ['a', false, () => ({ plots: [] })], ['d', false, () => ({ groups: [{ label: 'G', rows: [] }] })]]);
  assert.deepStrictEqual(found, {});
});

test('the button of a finding: named after it, hidden while it waits for its charts', () => {
  const cards = { a: { title: 'A "a"', plots: [{}] }, b: { title: 'B', groups: [] } };
  assert.strictEqual(S.findingButton(cards, 'a'), S.buttonHtml('sc-a', 'A "a"', true));
  assert.strictEqual(S.findingButton(cards, 'b'), S.buttonHtml('sc-b', 'B', false));
  assert.strictEqual(S.findingButton(cards, 'c'), '');
});

test('the buttons of a page: each saves its own picture, and those of charts show once drawn', async t => {
  const files = [], buttons = {}, made = [];
  const button = () => { const b = { hidden: true, getAttribute: () => null, setAttribute() {}, addEventListener: (type, fn) => { b.click = fn; } }; return b; };
  buttons['sc-rows'] = button(); buttons['sc-plots'] = button();
  global.document = { getElementById: id => buttons[id], body: { appendChild() {} }, createElement: tag => {
    if (tag === 'a') return { click() { files.push(this.download); }, remove() {} };
    const m = mockCanvas();
    made.push(m);
    return Object.assign(m.canvas, { toBlob: done => done({}) });
  } };
  const { createObjectURL, revokeObjectURL } = URL;
  Object.assign(URL, { createObjectURL: () => 'blob:x', revokeObjectURL() {} });
  const plotly = mockPlotly();
  global.window = { Plotly: plotly };
  const { fetch } = global;
  global.fetch = async () => ({ ok: true, json: async () => ({ updated: UPDATED }) });
  t.after(() => { delete global.document; delete global.window; global.fetch = fetch;
    Object.assign(URL, { createObjectURL, revokeObjectURL }); });
  withImage(t);

  const cards = { rows: card({ groups: [{ label: '', rows: someRows }] }), plots: card({ plots: plots(1) }) };
  S.wireFindings(cards, 'home-court');
  buttons['sc-rows'].hidden = false;
  S.showFindings(cards);
  assert.strictEqual(buttons['sc-plots'].hidden, false);

  await buttons['sc-plots'].click();
  await buttons['sc-rows'].click();
  assert.deepStrictEqual(files, ['home-court-plots.png', 'home-court-rows.png']);
  assert.strictEqual(plotly.calls.length, 1);
  for (const m of made) assert.ok(m.texts().some(e => e.text === 'Data: euroleague.net and FIBA, 31 December 2026'));
});

test('a card that cannot be built is left out and the others are there', t => {
  const said = [];
  t.mock.method(console, 'error', (...args) => said.push(args));
  const broken = () => { throw new TypeError('no rows'); };
  const groups = () => ({ groups: [{ label: 'G', rows: someRows }] });
  const found = S.findingCards('Home Court', PARTS, [['a', false, broken], ['b', false, groups]]);
  assert.deepStrictEqual(Object.keys(found), ['b']);
  assert.strictEqual(said.length, 1);
});

test('words to go before the note of a finding', () => {
  const found = S.findingCards('Home Court', PARTS, [['a', false, () => ({ lead: 'First.', groups: [{ rows: someRows }] })],
    ['d', false, () => ({ lead: 'First.', groups: [{ rows: someRows }] })]]);
  assert.deepStrictEqual([found.a.note, found.d.note], ['First. Short note.', 'First.']);
});

// ---------- After the final review ----------

const INDEX = status => ({ current: 2026, seasons: [{ season: 2026, status }, { season: 2025, status: 'done' }] });
/* fetch that answers the season list; `answer` = the body, or an Error for a request that fails. */
function seasonList(t, answer, ok = true) {
  const real = global.fetch;
  t.after(() => { global.fetch = real; });
  global.fetch = url => {
    assert.strictEqual(url, 'data/season_pages/index.json');
    return answer instanceof Error ? Promise.reject(answer) : Promise.resolve({ ok, json: () => Promise.resolve(answer) });
  };
}

test('openSeason: the code of the season being played, empty when none is, null when the list did not load', async t => {
  seasonList(t, INDEX('playing'));
  assert.strictEqual(await S.openSeason(), 'E2026');
  seasonList(t, INDEX('done'));
  assert.strictEqual(await S.openSeason(), '');
  for (const [answer, ok] of [[new Error('offline')], [INDEX('playing'), false], [{}], [null]]) {
    seasonList(t, answer, ok);
    assert.strictEqual(await S.openSeason(), null);
  }
});

const THREE = player([season(2024, 'PAN', 8), season(2025, 'PAN', 9), season(2026, 'PAN', 30)]);

test('career: with no season open the last one is an ordinary bar with its year, and may be the best', () => {
  assert.deepStrictEqual(model(THREE, { current: '' }).bars[2], { label: "'27", v: 30, now: false, best: true });
  assert.ok(model(player([season(2025, 'PAN', 8)]), { current: '' }).bars.every(b => !b.best), 'still two seasons for gold');
});

/* setupCareerImage of player.js with its page around it; resolves to the model it draws. */
async function pageModel(t, list) {
  seasonList(t, list);
  const source = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/player.js'), 'utf8');
  const body = /^function setupCareerImage[\s\S]*?^}/m.exec(source)[0];
  let make, drawn;
  const ShareCard = Object.assign({}, S, { wire: (button, m) => { make = m; }, updatedDay: () => Promise.resolve(null),
    drawCareer: (canvas, model) => S.drawCareer(canvas, drawn = model, { logo: () => Promise.resolve(null) }) });
  require('node:vm').runInNewContext(body + '; setupCareerImage(player, "X");', { player: THREE, ShareCard,
    CURRENT_SEASON_CODE: 'E2026', Honours: { ready: Promise.resolve(), player: () => [], early: () => '' },
    PlayerNames: { full: n => n, surname: n => n },
    document: { getElementById: () => ({}), createElement: () => mockCanvas().canvas } });
  await make();
  return drawn.bars.map(b => [b.label, b.best]);
}

test('the picture of a career asks the season list whether a season is open', async t => {
  assert.deepStrictEqual(await pageModel(t, INDEX('playing')), [["'25", false], ["'26", true], ['so far', false]]);
  assert.deepStrictEqual(await pageModel(t, INDEX('done')), [["'25", false], ["'26", false], ["'27", true]]);
  // the list does not load: a picture all the same, with no season marked
  assert.deepStrictEqual(await pageModel(t, new Error('offline')), [["'25", false], ["'26", false], ["'27", false]]);
});

test('career: blocks known for only some of the seasons are said to be from the first with box scores', () => {
  const some = (bpg, year) => Object.assign(season(year, 'PAN', 8), { bpg });
  const note = (seasons, career, extra) => model(player(seasons, career), extra).note;
  const mixed = [some(null, 1999), some(0.5, 2001)];
  assert.strictEqual(note(mixed, AVERAGES, { early: 'Titles since 2000-01' }),
    'Includes FIBA’s seasons, 1991-92 to 1999-2000. Blocks since 2000-01. Titles since 2000-01');
  assert.ok(!note(mixed, Object.assign({}, AVERAGES, { bpg: null })).includes('Blocks'), 'no blocks at all: no tile');
  assert.ok(!note([some(0.5, 2001), some(0, 2002)], AVERAGES).includes('Blocks'), 'every season known');
});

test('career: the heading names the SuproLeague when every season was played there', async () => {
  const heading = async seasons => {
    const m = mockCanvas();
    await S.drawCareer(m.canvas, model(player(seasons)), { logo: () => Promise.resolve(null) });
    return m.texts()[0].text;
  };
  assert.strictEqual(await heading([season(2000, 'IRA', 8, 'S')]), 'CAREER IN THE SUPROLEAGUE');
  assert.strictEqual(await heading([season(2000, 'IRA', 8, 'S'), season(2001, 'PAN', 8)]), 'CAREER IN THE EUROLEAGUE');
});

test('download: the address of the file stays for a minute', async t => {
  const { clock, tap } = wired(t, () => Promise.resolve(picture));
  let revoked = 0;
  URL.revokeObjectURL = () => { revoked++; };
  tap();
  await settle();
  clock.tick(59999);
  assert.strictEqual(revoked, 0);
  clock.tick(1);
  assert.strictEqual(revoked, 1);
});

test('wire: a failure is said in the name of the button and logged', async t => {
  const said = [], real = console.error;
  console.error = (...args) => said.push(args);
  t.after(() => { console.error = real; });
  const error = new Error('no');
  const { button, clock, tap } = wired(t, () => Promise.reject(error));
  tap();
  await settle();
  assert.strictEqual(button.getAttribute('aria-label'), "Couldn't create image: A career");
  assert.ok(said.length === 1 && said[0].includes(error));
  clock.tick(2000);
  assert.strictEqual(button.getAttribute('aria-label'), 'Download image: A career');
});
