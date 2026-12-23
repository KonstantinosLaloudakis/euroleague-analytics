const test = require('node:test');
const assert = require('node:assert');

// The card only uses innerHTML, querySelector('.class'), hidden, dataset and listeners,
// so a small stand-in for an element is enough.
function fakeRoot() {
    let html = '', parts = {};
    const root = {
        hidden: true, dataset: {}, listeners: {},
        get innerHTML() { return html; },
        set innerHTML(v) { html = v; parts = {}; },
        querySelector(sel) {
            const cls = sel.slice(1);
            if (!new RegExp(`class="(?:[^"]* )?${cls}[ "]`).test(html)) return null;
            return parts[cls] || (parts[cls] = { hidden: false, textContent: '', innerHTML: '', value: '', setAttribute() {} });
        },
        addEventListener(type, fn) { (root.listeners[type] || (root.listeners[type] = [])).push(fn); },
        fire(type, target) { (root.listeners[type] || []).forEach(fn => fn({ target })); },
    };
    return root;
}

const player = (name, gp) => ({ code: name, name, gp, gs: 1, mpg: 10, heat: Array(40).fill(50) });
const season = (approx, ...names) => ({ approx, teams: {
    OLY: { players: [...names.map(n => player(n, 9)), player('BENCH', 1)] },
    PAN: { players: [player('PANPLAYER', 9)] },
} });
const INDEX = { OLY: [2008, 2025, 2026], PAN: [2026] };
const DATA = { 2008: season(true, 'OLD'), 2025: season(false, 'LAST'), 2026: season(false, 'NOW') };
const held = new Map();   // url -> release function, for loads that must finish late
const holds = new Set();

global.RotationHeat = require('../../docs/rotation-heat-core.js');
global.fetchJSON = url => {
    const m = url.match(/teams\/(\d+|index)\.json$/);
    const value = m[1] === 'index' ? INDEX : DATA[m[1]];
    if (!holds.has(url)) return Promise.resolve(value);
    return new Promise(resolve => held.set(url, () => resolve(value)));
};
global.TEAM_NAMES = { OLY: 'Olympiacos', PAN: 'Panathinaikos' };
global.teamInk = () => '#ff0000';
global.seasonLabel = s => `${s}-${String(s + 1).slice(-2)}`;
global.PlayerNames = { short: n => n, full: n => n };
global.PlayerLinks = { ready: Promise.resolve(), link: n => n };

const load = () => {   // a fresh module, so its season cache is empty
    delete require.cache[require.resolve('../../docs/rotation-heat.js')];
    return require('../../docs/rotation-heat.js');
};
const url = s => `data/rotations/teams/${s}.json`;
const tick = () => new Promise(r => setImmediate(r));
const grid = root => root.querySelector('.rh-grid').innerHTML;

test('newest season by default, with the picker', async () => {
    const root = fakeRoot();
    await load().mount(root, { team: 'OLY' });
    assert.strictEqual(root.hidden, false);
    assert.strictEqual(root.dataset.season, '2026');
    assert.match(grid(root), /NOW/);
    assert.match(root.querySelector('.rh-season').innerHTML, /2026-27[\s\S]*2025-26[\s\S]*2008-09/);
    assert.doesNotMatch(root.innerHTML, / id=/);
});

test('a given season without the picker, and the note as plain text', async () => {
    const root = fakeRoot();
    await load().mount(root, { team: 'OLY', season: 2008, picker: false, note: 'Includes <b>annulled</b> games' });
    assert.strictEqual(root.dataset.season, '2008');
    assert.match(grid(root), /OLD/);
    assert.strictEqual(root.querySelector('.rh-season'), null);
    assert.strictEqual(root.querySelector('.rh-extra').textContent, 'Includes <b>annulled</b> games');
    assert.strictEqual(root.querySelector('.rh-approx').hidden, false);
});

test('stays hidden without rotation data', async () => {
    const api = load();
    for (const opts of [{ team: 'XXX' }, { team: 'PAN', season: 2008, picker: false }]) {
        const root = fakeRoot();
        await api.mount(root, { team: 'OLY' });
        await api.mount(root, opts);
        assert.strictEqual(root.hidden, true, JSON.stringify(opts));
    }
});

test('a slower earlier mount never overwrites a later one', async () => {
    const api = load(), root = fakeRoot();
    holds.add(url(2008));
    const slow = api.mount(root, { team: 'OLY', season: 2008 });
    await tick();
    await api.mount(root, { team: 'PAN' });
    held.get(url(2008))();
    holds.clear();
    await slow;
    assert.strictEqual(root.dataset.team, 'PAN');
    assert.strictEqual(root.dataset.season, '2026');
    assert.match(grid(root), /PANPLAYER/);
});

test('a season still loading is dropped when the team or the pick changes', async () => {
    const api = load(), root = fakeRoot();
    await api.mount(root, { team: 'OLY' });
    const pick = s => {
        const sel = root.querySelector('.rh-season');
        sel.value = String(s);
        root.fire('change', Object.assign(sel, { closest: q => (q === '.rh-season' ? sel : null) }));
    };
    holds.add(url(2008));
    pick(2008);
    pick(2025);
    await tick();
    held.get(url(2008))();
    await tick();
    assert.strictEqual(root.dataset.season, '2025');
    assert.match(grid(root), /LAST/);

    const api2 = load();
    const other = fakeRoot();
    await api2.mount(other, { team: 'OLY' });
    other.querySelector('.rh-season').value = '2008';
    other.fire('change', { closest: () => other.querySelector('.rh-season') });
    await api2.mount(other, { team: 'PAN' });
    held.get(url(2008))();
    holds.clear();
    await tick();
    assert.strictEqual(other.dataset.season, '2026');
    assert.match(grid(other), /PANPLAYER/);
});

test('mounting again adds no listeners; show all and the readout follow the current card', async () => {
    const api = load(), root = fakeRoot();
    await api.mount(root, { team: 'PAN' });
    await api.mount(root, { team: 'OLY' });
    for (const type of ['click', 'mouseover', 'change']) assert.strictEqual(root.listeners[type].length, 1, type);
    const toggle = { closest: q => (q === '.rh-toggle' ? toggle : null) };
    assert.doesNotMatch(grid(root), /BENCH/);
    assert.strictEqual(root.querySelector('.rh-toggle').textContent, 'Show all (1 more)');
    root.fire('click', toggle);
    assert.match(grid(root), /BENCH/);
    const rect = { dataset: { m: '4' }, closest: q => (q === 'rect[data-m]' ? rect : q === '.rh-row' ? { dataset: { i: '0' } } : null) };
    root.fire('mouseover', rect);
    assert.match(root.querySelector('.rh-readout').textContent, /^NOW · minute 5 /);
});
