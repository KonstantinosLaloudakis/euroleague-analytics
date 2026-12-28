const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const src = fs.readFileSync(path.join(__dirname, '..', '..', 'docs', 'constants.js'), 'utf8');
const ctx = { document: { addEventListener() {} } };
vm.createContext(ctx);
vm.runInContext(src, ctx);
const run = code => vm.runInContext(code, ctx);

test('replays exist from the first season with play-by-play', () => {
    assert.deepStrictEqual([2000, 2006, 2007, 2026].map(s => run(`hasReplay(${s})`)), [false, false, true, true]);
});

test('every season but 2000-01 had a Final Four', () => {
    assert.deepStrictEqual([2000, 2001, 2007, 2026].map(s => run(`hasFinalFour(${s})`)), [false, true, true, true]);
    assert.strictEqual(run('FIRST_BOX_SEASON'), 2000);
    assert.strictEqual(run('FIRST_PBP_SEASON'), 2007);
});
