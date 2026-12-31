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
      return (...args) => { log.push({ op: k, args, font: t.font, fill: t.fillStyle, align: t.textAlign }); };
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
  const button = { textContent: 'Download image', addEventListener: (type, fn) => { if (type === 'click') click = fn; } };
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
