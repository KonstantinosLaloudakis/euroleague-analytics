const test = require('node:test');
const assert = require('node:assert');
const PC = require('../../docs/percentile-card.js');
const HeatShade = require('../../docs/heat-shade.js');

const STATS = ['min', 'pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fd', 'fg2_pct', 'fg3_pct', 'ft_pct', 'ts_pct', 'pir'];
const seq = f => STATS.map((_, i) => f(i));

function makeFile(current) {
  const file = {
    season: current ? 2026 : 2010, label: current ? '2026-27' : '2009-10', min_gp: 5, stats: STATS,
    peers: { season: 241, all: 5148, all_range: '2007-08 to 2025-26' },
    players: {
      A: { name: 'VEZENKOV, SASHA', team: 'OLY', gp: 20, ok: true,
        v: seq(i => 10 + i + 0.04), s: seq(i => 50 + i), a: seq(i => 30 + i) },
      B: { name: 'A<B, TEST', team: 'PAN', gp: 3, ok: false,
        v: seq(i => 5 + i), s: seq(() => null), a: seq(() => null) },
      C: { name: 'MIROTIC, NIKOLA', team: 'BAR', gp: 20, ok: true,
        v: seq(i => 1 + i), s: seq(i => (i === 9 ? null : 60 + i)), a: seq(() => 40) },
    },
  };
  if (current) {
    file.impact = ['rapm', 'wpa', 'tpm40', 'mvp'];
    file.peers.position = { Guard: 113, Forward: 98, Center: 54 };
    Object.assign(file.players.A, { pos: 'Forward', p: seq(i => 70 + i),
      iv: [2.1, 3.0, 4.5, 60.2], is: [80, 81, 82, 83], ip: [90, 91, 92, 93] });
    Object.assign(file.players.C, { pos: 'Forward', p: seq(() => 1), iv: [-0.4, 1, 2, 3],
      is: [1, 2, 3, 4], ip: [5, 6, 7, 8] });
  }
  return file;
}

const deps = {
  heat: HeatShade,
  names: { full: n => n.split(', ').reverse().join(' '), surname: n => n.split(', ')[0].replace(/^./, c => c + '').toString().toLowerCase().replace(/^./, c => c.toUpperCase()) },
  logo: (c, size) => '<img class="logo" data-c="' + c + '" data-s="' + size + '">',
};

test('model returns rows in stat order with labels', () => {
  const m = PC.model(makeFile(false), 'A', { mode: 'season' });
  assert.strictEqual(m.rows.length, 13);
  assert.strictEqual(m.rows[0].label, 'Minutes');
  assert.strictEqual(m.rows[7].label, 'Fouls drawn');
  assert.strictEqual(m.rows[11].label, 'True shooting');
  assert.strictEqual(m.label, '2009-10');
});

test('season mode uses s, all mode uses a, byPosition uses p', () => {
  const f = makeFile(true);
  assert.strictEqual(PC.model(f, 'A', { mode: 'season' }).rows[2].pct, 52);
  assert.strictEqual(PC.model(f, 'A', { mode: 'all' }).rows[2].pct, 32);
  assert.strictEqual(PC.model(f, 'A', { mode: 'season', byPosition: true }).rows[2].pct, 72);
});

test('peerText', () => {
  const f = makeFile(true);
  assert.strictEqual(PC.model(f, 'A', { mode: 'season' }).peerText, 'vs 241 players with 5+ games');
  assert.strictEqual(PC.model(f, 'A', { mode: 'season', byPosition: true }).peerText, 'vs 98 forwards with 5+ games');
  assert.strictEqual(PC.model(f, 'A', { mode: 'all' }).peerText, 'vs 5,148 seasons, 2007-08 to 2025-26');
});

test('canPosition only for current file, season mode, player with pos', () => {
  const f = makeFile(true);
  assert.strictEqual(PC.model(f, 'A', { mode: 'season' }).canPosition, true);
  assert.strictEqual(PC.model(f, 'A', { mode: 'all' }).canPosition, false);
  assert.strictEqual(PC.model(f, 'B', { mode: 'season' }).canPosition, false);
  assert.strictEqual(PC.model(makeFile(false), 'A', { mode: 'season' }).canPosition, false);
});

test('null rank row', () => {
  const r = PC.model(makeFile(true), 'C', { mode: 'season' }).rows[9];
  assert.strictEqual(r.pct, null);
  assert.strictEqual(r.note, 'Too few attempts to rank');
  assert.strictEqual(PC.model(makeFile(true), 'C', { mode: 'season' }).rows[7].note, null);
});

test('not qualified', () => {
  const m = PC.model(makeFile(false), 'B', { mode: 'season' });
  assert.ok(m.rows.every(r => r.pct === null && r.note === null));
  const html = PC.cardHtml(m, deps);
  assert.ok(html.includes('Too few games to rank: 3 of 5 needed'));
  assert.ok(!html.includes('pct-bar'));
});

test('impact only in season mode of a current file', () => {
  const f = makeFile(true);
  const m = PC.model(f, 'A', { mode: 'season' });
  assert.deepStrictEqual(m.impact.map(r => r.label), ['RAPM', 'WPA', 'TPM per 40', 'MVP score']);
  assert.strictEqual(m.impact[0].value, '+2.1');
  assert.strictEqual(m.impact[0].pct, 80);
  assert.strictEqual(PC.model(f, 'A', { mode: 'season', byPosition: true }).impact[0].pct, 90);
  assert.strictEqual(PC.model(f, 'A', { mode: 'all' }).impact, null);
  assert.strictEqual(PC.model(makeFile(false), 'A', { mode: 'season' }).impact, null);
});

test('missing player returns null; compareHtml tolerates null', () => {
  const f = makeFile(true);
  assert.strictEqual(PC.model(f, 'ZZ', { mode: 'season' }), null);
  const m = PC.model(f, 'A', { mode: 'season' });
  const html = PC.compareHtml(null, m, ['#111', '#222'], deps);
  assert.ok(html.includes('not available'));
});

test('compareHtml pairs bars in player colours', () => {
  const f = makeFile(true);
  const a = PC.model(f, 'A', { mode: 'season' }), c = PC.model(f, 'C', { mode: 'season' });
  const html = PC.compareHtml(a, c, ['#111111', '#222222'], deps);
  assert.ok(html.includes('background:#111111') && html.includes('background:#222222'));
  assert.ok(html.includes('Impact'));
  assert.ok(html.includes('data-pct-download'));
});

test('formatValue', () => {
  assert.strictEqual(PC.formatValue('rapm', 2.1), '+2.1');
  assert.strictEqual(PC.formatValue('rapm', -0.4), '-0.4');
  assert.strictEqual(PC.formatValue('rapm', -0.04), '0.0');
  assert.strictEqual(PC.formatValue('rapm', 0.04), '0.0');
  // stored in percentage points, shown as 1.0 = 100 of them, the unit of Scoring WPA
  assert.strictEqual(PC.formatValue('wpa', 777.1), '+7.8');
  assert.strictEqual(PC.formatValue('wpa', -120), '-1.2');
  assert.strictEqual(PC.formatValue('wpa', -3), '0.0');
  assert.strictEqual(PC.formatValue('pts', 19.8), '19.8');
  assert.strictEqual(PC.formatValue('pts', null), '–');
});

test('fileName', () => {
  assert.strictEqual(PC.fileName(['Vezenkov'], '2026-27'), 'vezenkov-2026-27-percentiles.png');
  assert.strictEqual(PC.fileName(['Mirotić', 'Vezenkov'], '2026-27'), 'mirotic-vs-vezenkov-percentiles.png');
});

test('cardHtml escapes names and has download and footer', () => {
  const m = PC.model(makeFile(false), 'B', { mode: 'season' });
  const html = PC.cardHtml(m, deps);
  assert.ok(html.includes('TEST A&lt;B'));
  assert.ok(!html.includes('A<B'));
  assert.ok(html.includes('Download image'));
  assert.ok(html.includes('EuroLeague Analytics · since 2007-08'));
  assert.ok(html.includes('<button type="button" class="pct-download" data-pct-download>'));
});

test('cardHtml bars use heat shade and pct width', () => {
  const html = PC.cardHtml(PC.model(makeFile(true), 'A', { mode: 'season' }), deps);
  assert.ok(html.includes('width:50%;background:rgba(168,85,247,0.300)'));
  assert.ok(html.includes('Impact · this season only'));
});

// ---- drawImage smoke tests with a mock canvas ----
function mockCanvas() {
  const texts = [];
  const handler = {
    get(t, k) {
      if (k === 'fillText') return (s) => { texts.push(String(s)); };
      if (k in t) return t[k];
      return () => {};
    },
    set(t, k, v) { t[k] = v; return true; },
  };
  const ctx = new Proxy({}, handler);
  return { canvas: { width: 0, height: 0, getContext: () => ctx }, texts };
}

test('drawImage: single player draws the name', async () => {
  const { canvas, texts } = mockCanvas();
  const m = PC.model(makeFile(true), 'A', { mode: 'season' });
  await PC.drawImage(canvas, [m], {});
  assert.strictEqual(canvas.width, 1200);
  assert.strictEqual(canvas.height, 1350);
  assert.ok(texts.some(t => t.includes('VEZENKOV') || t.includes('Vezenkov')), texts.join('|'));
});

test('drawImage: every row of a card with impact ends above the footer', async () => {
  for (const codes of [['A'], ['A', 'C'], ['B', 'B']]) {
    const f = makeFile(true);
    Object.assign(f.players.B, { iv: [1, 2, 3, 4], is: [null, null, null, null], ip: [null, null, null, null] });
    const at = {};
    const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : (s, x, y) => { if (k === 'fillText') at[s] = y; }) });
    await PC.drawImage({ getContext: () => ctx }, codes.map(c => PC.model(f, c, {})), { colors: ['#111', '#222'] });
    assert.ok(at['Fouls drawn'] > at.Turnovers && at['Fouls drawn'] < at['2P%'], codes.join());
    assert.ok(at['MVP score'] < 1350 - 90, codes.join() + ' ' + at['MVP score']);
    assert.ok(at['Fouls drawn'] - at.Turnovers >= 48, codes.join());   // two bars and a gap
  }
});

test('drawImage: pair draws both names', async () => {
  const { canvas, texts } = mockCanvas();
  const f = makeFile(true);
  await PC.drawImage(canvas, [PC.model(f, 'A', {}), PC.model(f, 'C', {})], { colors: ['#111', '#222'] });
  assert.ok(texts.some(t => /vezenkov/i.test(t)));
  assert.ok(texts.some(t => /mirotic/i.test(t)));
});

test('drawImage: a throwing logo function is safe', async () => {
  const { canvas, texts } = mockCanvas();
  const m = PC.model(makeFile(true), 'A', {});
  await PC.drawImage(canvas, [m], { logo: () => { throw new Error('boom'); } });
  assert.ok(texts.some(t => /vezenkov/i.test(t)));
});

test('pairColors: same colour gives B a neutral', () => {
  assert.deepStrictEqual(PC.pairColors('#AA0000', '#aa0000'), ['#AA0000', '#cbd5e1']);
  assert.deepStrictEqual(PC.pairColors('#111111', '#222222'), ['#111111', '#222222']);
});

test('compare note names the player', () => {
  const f = makeFile(false);
  const html = PC.compareHtml(PC.model(f, 'A', {}), PC.model(f, 'B', {}), ['#111', '#222'], deps);
  assert.ok(html.includes(': too few games to rank: 3 of 5 needed'), html);
});

test('canPosition needs a count for the position', () => {
  const f = makeFile(true);
  f.peers.position = {};
  f.players.A.pos = 'Forward';
  assert.strictEqual(PC.model(f, 'A', { mode: 'season' }).canPosition, false);
  f.peers.position = { Forward: 98 };
  assert.strictEqual(PC.model(f, 'A', { mode: 'season' }).canPosition, true);
  f.peers.position = { Wing: 10 }; f.players.A.pos = 'Wing';
  assert.ok(PC.model(f, 'A', { mode: 'season', byPosition: true }).peerText.includes('wings'));
});

test('fileName never starts with a hyphen', () => {
  assert.strictEqual(PC.fileName(['', 'Smith'], '2025-26'), 'player-vs-smith-percentiles.png');
  assert.strictEqual(PC.fileName([''], '2025-26'), 'player-2025-26-percentiles.png');
});

test('drawImage footer carries the site address', async () => {
  const { canvas, texts } = mockCanvas();
  await PC.drawImage(canvas, [PC.model(makeFile(true), 'A', {})], {});
  assert.ok(texts.includes('konstantinoslaloudakis.github.io/euroleague-analytics'));
});

test('image labels the percentile column', async () => {
  const { canvas, texts } = mockCanvas();
  await PC.drawImage(canvas, [PC.model(makeFile(true), 'A', {})], {});
  assert.ok(texts.includes('PERCENTILE'), texts.join('|'));
});

// ---- logos ----
async function drawnWithLogo(logo) {
  const log = [];
  const ctx = new Proxy({}, {
    get(t, k) { return k in t ? t[k] : () => { log.push({ op: k, fill: t.fillStyle }); }; },
  });
  await PC.drawImage({ getContext: () => ctx }, [PC.model(makeFile(true), 'A', {})], { logo });
  return log;
}

test('drawImage: a logo is drawn on a light tile', async () => {
  const log = await drawnWithLogo(() => Promise.resolve({ width: 64, height: 64 }));
  const tile = log.findIndex(e => e.op === 'fill' && e.fill === '#f0f0f5');
  assert.ok(tile >= 0 && tile < log.findIndex(e => e.op === 'drawImage'));
});

test('drawImage: without a logo there is no tile and no badge', async () => {
  const log = await drawnWithLogo(() => Promise.resolve(null));
  assert.ok(!log.some(e => e.op === 'drawImage' || (e.op === 'fill' && e.fill === '#f0f0f5')));
});
