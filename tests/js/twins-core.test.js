const test = require('node:test');
const assert = require('node:assert');
const { seasonsWithTwins, defaultSeason, seasonLabel, rows } = require('../../docs/twins-core.js');

const tw = (code, season) => ({ code, name: 'N ' + code, season, team: 'OLY', score: 80, line: { ppg: 10, rpg: 3, apg: 2 } });
const FILE = {
  code: 'X',
  seasons: {
    '2021': { team: 'OLY', gp: 30, mpg: 20, line: { ppg: 1, rpg: 1, apg: 1 }, twins: [tw('A', 2012), tw('B', 2009)] },
    '2023': { team: 'OLY', gp: 30, mpg: 20, line: { ppg: 1, rpg: 1, apg: 1 }, twins: [] },
    '2019': { team: 'OLY', gp: 30, mpg: 20, line: { ppg: 1, rpg: 1, apg: 1 }, twins: [tw('C', 2015)] },
  },
};

test('seasonsWithTwins lists seasons with twins, newest first', () => {
  assert.deepStrictEqual(seasonsWithTwins(FILE), [2021, 2019]);
});

test('defaultSeason skips a newer season with an empty list', () => {
  assert.strictEqual(defaultSeason(FILE), 2021);
});

test('defaultSeason is null without seasons', () => {
  assert.strictEqual(defaultSeason({ code: 'X', seasons: {} }), null);
  assert.strictEqual(defaultSeason(null), null);
  assert.deepStrictEqual(seasonsWithTwins({}), []);
});

test('seasonLabel', () => {
  assert.strictEqual(seasonLabel(2022), '2022-23');
  assert.strictEqual(seasonLabel(2009), '2009-10');
});

test('rows keeps file order and labels each twin season', () => {
  const r = rows(FILE, 2021);
  assert.deepStrictEqual(r.map(x => x.code), ['A', 'B']);
  assert.deepStrictEqual(r.map(x => x.label), ['2012-13', '2009-10']);
  assert.strictEqual(r[0].name, 'N A');
  assert.strictEqual(r[0].score, 80);
  assert.deepStrictEqual(r[0].line, { ppg: 10, rpg: 3, apg: 2 });
  assert.deepStrictEqual(rows(FILE, 1999), []);
});
