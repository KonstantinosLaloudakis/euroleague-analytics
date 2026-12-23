const test = require('node:test');
const assert = require('node:assert/strict');
const R = require('../../docs/rivalry-text.js');

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const names = { OLY: 'Olympiacos', PAN: 'Panathinaikos' };
const deps = {
  players: { '008811': 'FALL, MOUSTAPHA', '000001': "O'NEALE, ROYCE", '000002': 'NOPAGE, SOME' },
  teamName: c => names[c] || c,
  fullName: raw => raw.split(', ').reverse().join(' ').replace(/\b(\w)(\w*)/g, (m, a, b) => a + b.toLowerCase()),
  escape: esc,
  link: (raw, label, id) => (id === '000002' ? esc(label) : `<a href="p/${id}">${esc(label)}</a>`),
};

test('pairKey sorts codes', () => {
  assert.equal(R.pairKey('PAN', 'OLY'), 'OLY-PAN');
  assert.equal(R.pairKey('OLY', 'PAN'), 'OLY-PAN');
});

test('fill html: team and player tokens', () => {
  const out = R.fill("{t:PAN}'s win over {t:OLY}; {p:008811} played", 'html', deps);
  assert.equal(out, 'Panathinaikos&#39;s win over Olympiacos; <a href="p/008811">Moustapha Fall</a> played');
});

test('fill copy: plain text, nothing escaped', () => {
  const out = R.fill("{t:PAN}'s win; {p:000001} & {p:008811}", 'copy', deps);
  assert.equal(out, "Panathinaikos's win; Royce O'Neale & Moustapha Fall");
});

test('fill html escapes apostrophe in player name via link', () => {
  const out = R.fill('{p:000001}', 'html', deps);
  assert.ok(out.includes('&#39;'));
});

test('fill: unknown player id falls back to the id, unknown team to the code', () => {
  assert.equal(R.fill('{p:999} {t:XYZ}', 'copy', deps), '999 XYZ');
  assert.equal(R.fill('{p:999} {t:XYZ}', 'html', deps), '999 XYZ');
});

test('fill html: literal text is escaped, link may be plain text', () => {
  assert.equal(R.fill('A <b> & {p:000002}', 'html', deps), 'A &lt;b&gt; &amp; Some Nopage');
});

test('summary variants', () => {
  const s = (p) => R.summary(p, 'OLY', 'PAN', '2007-08', deps.teamName);
  assert.equal(s({ meetings: 25, wins: { OLY: 18, PAN: 7 } }), 'Olympiacos lead 18-7 · 25 EuroLeague meetings since 2007-08');
  assert.equal(s({ meetings: 25, wins: { OLY: 7, PAN: 18 } }), 'Panathinaikos lead 18-7 · 25 EuroLeague meetings since 2007-08');
  assert.equal(s({ meetings: 6, wins: { OLY: 3, PAN: 3 } }), 'Series tied 3-3 · 6 EuroLeague meetings since 2007-08');
  assert.equal(s({ meetings: 1, wins: { OLY: 1 } }), 'Olympiacos lead 1-0 · 1 EuroLeague meeting since 2007-08');
  assert.equal(s({ meetings: 0, wins: {}, last: null, facts: [] }), 'No EuroLeague meetings since 2007-08.');
  assert.equal(s(undefined), 'No EuroLeague meetings since 2007-08.');
});

test('shareUrl', () => {
  assert.equal(R.shareUrl({ origin: 'https://x.io', pathname: '/h2h.html' }, 'OLY', 'PAN'), 'https://x.io/h2h.html?a=OLY&b=PAN');
});

test('hasPair: undefined pair is not shown, zero meetings is', () => {
  assert.strictEqual(R.hasPair(undefined), false);
  assert.strictEqual(R.hasPair({ meetings: 0 }), true);
  assert.strictEqual(R.hasPair({ meetings: 3 }), true);
});
