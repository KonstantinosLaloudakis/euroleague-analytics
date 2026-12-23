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
const broken = new Set();   // urls that fail while listed (looked up when the answer is due)
const asked = [];

global.RotationHeat = require('../../docs/rotation-heat-core.js');
global.fetchJSON = url => {
    const m = url.match(/teams\/(\d+|index)\.json$/);
    const value = m[1] === 'index' ? INDEX : DATA[m[1]];
    asked.push(url);
    const answer = () => (broken.has(url) ? Promise.reject(new Error('HTTP 503')) : Promise.resolve(value));
    if (!holds.has(url)) return answer();
    return new Promise(resolve => held.set(url, () => resolve(answer())));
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

const pickSeason = (root, s) => {
    const sel = root.querySelector('.rh-season');
    sel.value = String(s);
    root.fire('change', { closest: q => (q === '.rh-season' ? sel : null) });
};

test('a season that failed to load says so and is asked for again on the next try', async () => {
    const api = load(), root = fakeRoot();
    await api.mount(root, { team: 'OLY' });
    broken.add(url(2008));
    asked.length = 0;
    pickSeason(root, 2008);
    await tick();
    assert.match(grid(root), /Olympiacos in 2008-09 is unavailable/);
    broken.clear();
    pickSeason(root, 2025);
    await tick();
    pickSeason(root, 2008);
    await tick();
    assert.match(grid(root), /OLD/);
    pickSeason(root, 2025);
    await tick();
    assert.match(grid(root), /LAST/);
    assert.deepStrictEqual(asked, [url(2008), url(2025), url(2008)]);   // what did load is kept
});

test('a late failure never overwrites a newer choice', async () => {
    const api = load(), root = fakeRoot();
    await api.mount(root, { team: 'OLY' });
    holds.add(url(2008));
    broken.add(url(2008));
    pickSeason(root, 2008);
    pickSeason(root, 2025);
    await tick();
    assert.match(grid(root), /LAST/);
    held.get(url(2008))();
    holds.clear();
    await tick();
    broken.clear();
    assert.strictEqual(root.dataset.season, '2025');
    assert.match(grid(root), /LAST/);
});

test('without the picker there is nothing else to choose: a failed or empty season hides the card', async () => {
    const api = load(), root = fakeRoot();
    broken.add(url(2025));
    await api.mount(root, { team: 'OLY', season: 2025, picker: false });
    assert.strictEqual(root.hidden, true);
    await api.mount(root, { team: 'OLY', season: 2025 });
    assert.strictEqual(root.hidden, false);
    assert.match(grid(root), /unavailable/);
    broken.clear();
    await api.mount(root, { team: 'OLY', season: 2025, picker: false });
    assert.strictEqual(root.hidden, false);
    INDEX.PAN.push(2007);
    DATA[2007] = { teams: {} };
    await api.mount(root, { team: 'PAN', season: 2007, picker: false });
    assert.strictEqual(root.hidden, true);
});

test('a failed player index leaves the card with plain names', async () => {
    const links = global.PlayerLinks, root = fakeRoot();
    const ready = Promise.reject(new Error('index'));
    ready.catch(() => {});
    global.PlayerLinks = Object.assign({}, links, { ready });
    try {
        await load().mount(root, { team: 'OLY' });
    } finally { global.PlayerLinks = links; }
    assert.strictEqual(root.hidden, false);
    assert.match(grid(root), /NOW/);
});

test('names by code replace the file\'s own in the rows and the readout; other players keep theirs', async () => {
    const root = fakeRoot();
    await load().mount(root, { team: 'OLY', season: 2025, names: new Map([['LAST', 'Better <Name>']]) });
    assert.match(grid(root), /Better/);
    assert.doesNotMatch(grid(root), /LAST/);
    const rect = { dataset: { m: '4' }, closest: q => (q === 'rect[data-m]' ? rect : q === '.rh-row' ? { dataset: { i: '0' } } : null) };
    root.fire('mouseover', rect);
    assert.match(root.querySelector('.rh-readout').textContent, /^Better <Name> · minute 5 /);
    const plain = fakeRoot();
    await load().mount(plain, { team: 'OLY', season: 2025, names: new Map() });
    assert.match(grid(plain), /LAST/);
});

test('played: a line only when fewer games are charted, for the season shown', async () => {
    DATA[2025].teams.OLY.games = 17;
    const note = async opts => {
        const root = fakeRoot();
        await load().mount(root, Object.assign({ team: 'OLY', season: 2025, picker: false }, opts));
        return root.querySelector('.rh-games') && root.querySelector('.rh-games').textContent;
    };
    assert.match(await note({ played: 22 }), /^Covers 17 of 22 games\. For the others, /);
    assert.match(await note({ played: 18 }), /^Covers 17 of 18 games\. For the other one, /);
    assert.strictEqual(await note({ played: 17 }), null);
    assert.strictEqual(await note({}), null);
    delete DATA[2025].teams.OLY.games;
    assert.strictEqual(await note({ played: 22 }), null);
});

test('season: the summary a page shares with the card, null when it fails', async () => {
    const api = load();
    asked.length = 0;
    assert.strictEqual(await api.season(2025), DATA[2025]);
    await api.mount(fakeRoot(), { team: 'OLY', season: 2025 });
    assert.deepStrictEqual(asked.filter(u => u === url(2025)), [url(2025)]);
    broken.add(url(2008));
    assert.strictEqual(await api.season(2008), null);
    broken.clear();
});

test('heading: h3 by default, another level when the page asks for it', async () => {
    const title = async opts => {
        const root = fakeRoot();
        await load().mount(root, Object.assign({ team: 'OLY' }, opts));
        return /<h(\d)>Rotation<\/h\1>/.exec(root.innerHTML)[1];
    };
    assert.strictEqual(await title({}), '3');
    assert.strictEqual(await title({ heading: 2 }), '2');
});
