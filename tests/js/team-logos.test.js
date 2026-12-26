const test = require('node:test');
const assert = require('node:assert');
const { createTeamLogos } = require('../../docs/team-logos.js');

const L = createTeamLogos({
  names: { OLY: 'Olympiacos', XYZ: 'A & "B"' },
  colorOf: () => '#ff0000',
  onColorOf: () => '#ffffff',
});

test('html renders the thumbnail at the requested size', () => {
  const h = L.html('OLY', { size: 28 });
  assert.ok(h.includes('src="logos/64/OLY.png"'));
  assert.ok(h.includes('width="28" height="28"'));
  assert.ok(L.html('OLY').includes('width="20" height="20"'));
});

test('html carries the full name as alt and title', () => {
  const h = L.html('OLY');
  assert.ok(h.includes('alt="Olympiacos"'));
  assert.ok(h.includes('title="Olympiacos"'));
});

test('a decorative logo is not read: the name stands beside it', () => {
  const h = L.html('OLY', { decorative: true });
  assert.ok(h.startsWith('<span class="team-logo-wrap" aria-hidden="true">'));
  assert.ok(h.includes('alt=""'));
  assert.ok(!h.includes('title='));
});

test('test_html_fallback_badge: badge has team colors and code', () => {
  const h = L.html('OLY');
  assert.ok(h.includes('class="team-badge" style="background:#ff0000;color:#ffffff">OLY</span>'));
  assert.ok(h.includes(`onerror="this.parentNode.classList.add('no-logo')"`));
});

test('test_html_escapes', () => {
  assert.ok(L.html('XYZ').includes('A &amp; &quot;B&quot;'));
});

test('unknown code falls back to the code as name', () => {
  assert.ok(L.html('ABC').includes('alt="ABC"'));
});

test('name gives the club for wide screens and its code, read as the name, for phones', () => {
  assert.equal(L.name('OLY'), '<span class="team-name-full">Olympiacos</span>'
    + '<abbr class="team-name-code" title="Olympiacos" aria-label="Olympiacos">OLY</abbr>');
  assert.ok(L.name('XYZ').includes('A &amp; &quot;B&quot;'));
  assert.ok(L.name('NEW').startsWith('<span class="team-name-full">NEW</span>'));
});
