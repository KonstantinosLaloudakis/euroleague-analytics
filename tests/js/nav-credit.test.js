// The credit to the league stands at the foot of every page: nav.js adds it, whether the page has a footer or not.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const NAV = fs.readFileSync(path.join(__dirname, '../../docs/nav.js'), 'utf8');

function element(tag) {
  return { tag, attrs: {}, children: [], setAttribute(k, v) { this.attrs[k] = v; }, append(...c) { this.children.push(...c); } };
}

function load({ footer, readyState }) {
  const body = element('body');
  const waiting = [];
  const document = {
    body, readyState, createElement: element, getElementById: () => null,
    querySelector: sel => (sel === '.site-footer' ? footer : null),
    addEventListener: (type, fn) => { if (type === 'DOMContentLoaded') waiting.push(fn); },
  };
  vm.runInNewContext(NAV, { document });
  return { body, ready: () => waiting.forEach(fn => fn()) };
}

const link = credit => credit.children.find(c => c.tag === 'a');

test('a page with a footer gets the credit inside it, once', () => {
  const footer = element('footer');
  const { body, ready } = load({ footer, readyState: 'loading' });
  assert.equal(footer.children.length, 0);   // the footer is not parsed yet while nav.js runs
  ready();
  assert.equal(footer.children.length, 1);
  assert.equal(link(footer.children[0]).attrs.href, 'https://www.euroleague.net');
  assert.equal(body.children.length, 0);
});

test('a page without a footer gets one with the credit', () => {
  const { body } = load({ footer: null, readyState: 'complete' });
  assert.equal(body.children.length, 1);
  assert.equal(body.children[0].attrs.class, 'site-footer');
  assert.equal(link(body.children[0].children[0]).attrs.href, 'https://www.euroleague.net');
});
