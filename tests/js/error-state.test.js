const test = require('node:test');
const assert = require('node:assert');
const ErrorState = require('../../docs/error-state.js');

test('escapes every field', () => {
  const out = ErrorState.html({
    title: '<b>', text: '"x" & y',
    actions: [{ label: '<i>', href: 'a"b' }],
  });
  assert.ok(out.includes('&lt;b&gt;'));
  assert.ok(out.includes('&quot;x&quot; &amp; y'));
  assert.ok(out.includes('&lt;i&gt;'));
  assert.ok(out.includes('a&quot;b'));
  assert.ok(!out.includes('<b>'));
  assert.ok(!out.includes('<i>'));
});

test('renders links and action buttons', () => {
  const out = ErrorState.html({
    title: 'T', text: 'X',
    actions: [
      { label: 'Player Stats', href: 'players.html' },
      { label: 'Search players', action: 'search' },
    ],
  });
  assert.match(out, /<a [^>]*href="players\.html"/);
  assert.ok(out.includes('<button type="button" data-error-action="search"'));
  assert.ok(out.includes('role="alert"'));
});

test('ignores unknown actions', () => {
  const out = ErrorState.html({
    title: 'T', text: 'body',
    actions: [{ label: 'X', action: 'explode' }, { label: 'Y' }],
  });
  assert.ok(!out.includes('explode'));
  assert.ok(!out.includes('>X</'));
  assert.ok(!out.includes('>Y</'));
});

test('loadFailed uses the standard copy', () => {
  const out = ErrorState.loadFailed();
  assert.ok(out.includes('Couldn&#39;t load the data') || out.includes("Couldn't load the data"));
  assert.ok(out.includes('Try reloading. If it keeps happening, the site may be mid-update.'));
  assert.ok(out.includes('data-error-action="reload"'));
  assert.ok(out.includes('>Reload<'));
});
