const test = require('node:test');
const assert = require('node:assert');
const { indexFromSearch, make } = require('../../docs/career-data.js');

const SEARCH = {
  season: 2026,
  players: [
    { c: 'B', n: 'ZETA, ANN', t: 'OLY', f: 2020, l: 2022, s: 3 },
    { c: 'A', n: 'ALPHA, BO', t: 'MUN/TEL', f: 2007, l: 2008, s: 2 },
  ],
  teams: [],
};

test('index: search-index rows become sorted {code, name, current_team, seasons} plus season years', () => {
  const idx = indexFromSearch(SEARCH);
  assert.deepStrictEqual(idx.players, [
    { code: 'A', name: 'ALPHA, BO', current_team: 'MUN/TEL', seasons: 2 },
    { code: 'B', name: 'ZETA, ANN', current_team: 'OLY', seasons: 3 },
  ]);
  assert.deepStrictEqual(idx.seasons, [2007, 2008, 2020, 2021, 2022]);
});

test('index: missing or empty input gives an empty index', () => {
  assert.deepStrictEqual(indexFromSearch(null), { players: [], seasons: [] });
});

function fakeFetch(files) {
  const calls = [];
  const f = async (url) => {
    calls.push(url);
    if (!(url in files)) return { ok: false, status: 404, json: async () => { throw new Error('no'); } };
    const v = files[url];
    if (v instanceof Error) return { ok: false, status: 500, json: async () => { throw v; } };
    return { ok: true, status: 200, json: async () => v };
  };
  f.calls = calls;
  return f;
}

test('player: fetches data/careers/{code}.json once and caches it', async () => {
  const f = fakeFetch({ 'data/careers/A.json': { name: 'ALPHA, BO', seasons: [] } });
  const cd = make(f);
  assert.deepStrictEqual(await cd.player('A'), { name: 'ALPHA, BO', seasons: [] });
  await cd.player('A');
  assert.deepStrictEqual(f.calls, ['data/careers/A.json']);
});

test('player: unknown code resolves to null; empty code does not fetch', async () => {
  const f = fakeFetch({});
  const cd = make(f);
  assert.strictEqual(await cd.player('NOPE'), null);
  assert.strictEqual(await cd.player(''), null);
  assert.deepStrictEqual(f.calls, ['data/careers/NOPE.json']);
});

test('player: a server error rejects and is not cached', async () => {
  const files = { 'data/careers/A.json': new Error('boom') };
  const f = fakeFetch(files);
  const cd = make(f);
  await assert.rejects(cd.player('A'));
  files['data/careers/A.json'] = { name: 'ALPHA, BO' };
  assert.deepStrictEqual(await cd.player('A'), { name: 'ALPHA, BO' });
});

test('index: loads search_index.json once', async () => {
  const f = fakeFetch({ 'data/current/search_index.json': SEARCH });
  const cd = make(f);
  const [a, b] = await Promise.all([cd.index(), cd.index()]);
  assert.strictEqual(a, b);
  assert.strictEqual(a.players.length, 2);
  assert.deepStrictEqual(f.calls, ['data/current/search_index.json']);
});
