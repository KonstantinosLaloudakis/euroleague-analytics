const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { groupsHtml } = require('../../docs/hub-pages.js');
const nav = require('../../docs/nav.js');

test('the Season Hub lists every page of the menu but itself, with its description', () => {
  const html = groupsHtml(nav.NAV_GROUPS, 'index.html');
  for (const g of nav.NAV_GROUPS) assert.ok(html.includes('<h3>' + g.label + '</h3>'), g.label);
  const listed = [...html.matchAll(/href="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(listed, nav.NAV_GROUPS.flatMap(g => g.links).map(l => l.href).filter(h => h !== 'index.html'));
  assert.ok(html.includes('What each game of the next round is worth'));
});

test('text is escaped', () => {
  assert.ok(groupsHtml([{ label: 'A&B', links: [{ href: 'x.html', text: '<b>', desc: 'd' }] }], '').includes('&lt;b&gt;'));
});

test('wpaText and the banner of an archived season (constants.js)', () => {
  const box = { document: { addEventListener() {} }, window: {} };
  vm.createContext(box);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../docs/constants.js'), 'utf8'), box);
  assert.deepEqual([777.1, -120, 3, -3, null].map(box.wpaText), ['+7.8', '-1.2', '0.0', '0.0', '0.0']);
});
