const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');

const SPEC = { page: 'the-bonus.html', body: 'tb-body' };
const INDEX = 'team_fouls/index.json';
const data = () => json(INDEX);
const newest = () => data().seasons[0];
const teamFile = s => 'team_fouls/' + s + '.json';
const teams = s => Object.keys(json(teamFile(s)).teams).length;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const load = (search = '', files, extra) => open(SPEC, search, files, extra);
const part = (body, id) => (body.split('<section class="stat-card tb-card" id="' + id + '"')[1] || '').split('</section>')[0];
const teamRows = p => (p.el('tb-table').innerHTML.split('<tbody>')[1] || '').split('</tbody>')[0].split('<tr>').slice(1);
const IDS = ['price', 'value', 'target', 'size', 'habit', 'teams'];
const settle = () => new Promise(r => setTimeout(r, 20));
const pick = async (p, season) => {
  const select = p.el('tb-season');
  select.value = String(season);
  select.listeners.change[0]();
  await settle();
};

test('the real files: every title and text, the parts in order, every team', async () => {
  const d = data(), p = await load();
  assert.deepEqual(p.errors, []);
  assert.ok(p.body.includes(esc(d.lede)));
  assert.ok(p.body.includes('Each team can commit four fouls in a quarter. From the fifth on, a foul by the defence on a player who is not shooting brings two free throws.'));
  for (const [key, x] of Object.entries(d.parts)) {
    for (const text of [x.title, x.text, x.note].filter(Boolean)) assert.ok(part(p.body, key).includes(esc(text)), key + ': ' + text);
  }
  const at = IDS.map(id => p.body.indexOf(' id="' + id + '"'));
  assert.ok(at.every(i => i >= 0) && at.join() === [...at].sort((a, b) => a - b).join(), at.join());
  assert.equal(teamRows(p).length, teams(newest()));
  assert.ok(p.body.includes('about.html#the-bonus'));
  assert.ok(!/undefined|NaN|>null</.test(p.body + p.el('tb-table').innerHTML));
});

test('"at the limit" is said of the team whose fouls they are', async () => {
  const p = await load();
  assert.ok(p.body.includes('A team is \u201cat the limit\u201d when it already has four or more fouls in the quarter as the other '
    + 'team\u2019s attack starts.'));
  assert.ok(p.body.includes('An attack is one team\u2019s turn with the ball; an offensive rebound keeps it going.'));
});

test('the balance comes first in the team table, and the order is said', async () => {
  const p = await load('?season=2025'), html = p.el('tb-table').innerHTML;
  const heads = [...html.matchAll(/<th scope="col">([^<]*)</g)].map(m => m[1]);
  assert.deepEqual(heads, ['Team', 'Balance, \u00b1 luck range', 'About points a game', 'Attacks against a team at the limit, a game',
    'Attacks defended at the limit, a game', 'Fouls a game', 'Games']);
  const d = data(), file = json(teamFile(2025)), t = file.teams.OLY;
  const oly = teamRows(p).find(r => r.includes('team=OLY'));
  const cells = [...oly.matchAll(/<td>([\s\S]*?)<\/td>/g)].map(m => m[1].replace(/<span.*|<\/?b>/g, ''));
  assert.deepEqual(cells, ['+' + t.net.toFixed(1), '+' + (t.net * d.limit.v).toFixed(1), t.e.toFixed(1), t.d.toFixed(1),
    t.fouls.toFixed(1), String(t.g)]);
  assert.ok(html.indexOf('Sorted by balance, highest first.') < html.indexOf('<table'));
});

test('a screen reader gets the luck ranges and the clubs\u2019 names', async () => {
  const d = data(), p = await load();
  const value = part(p.body, 'value');
  for (const v of d.value) assert.ok(value.includes(v.pts.toFixed(2) + '<span class="tb-hidden"> \u00b1' + v.e.toFixed(2)), v.k);
  const names = require('../../docs/constants.js').TEAM_NAMES, first = d.coaches[0].clubs[0];
  assert.match(part(p.body, 'habit'), new RegExp('<a class="tb-club" href="clubs\\.html\\?team=' + first.c
    + '"><abbr title="[^"]*" aria-hidden="true">' + first.c + '</abbr><span class="tb-hidden">' + esc(names[first.c]) + '</span> <span>'));
});

test('a change of season is said in a short line, not by reading the table', async () => {
  const p = await load();
  assert.ok(!/aria-live[^>]*id="tb-table"|id="tb-table"[^>]*aria-live/.test(p.body));
  assert.match(p.body, /<p class="tb-hidden" id="tb-status" role="status">/);
  await pick(p, 2016);
  assert.equal(p.el('tb-status').textContent, 'Teams of ' + seasonLabel(2016) + ' shown.');
  const q = await load('', { [teamFile(2014)]: null });
  await pick(q, 2014);
  assert.equal(q.el('tb-status').textContent, 'This season couldn\u2019t be loaded.');
});

test('who is fouled: six bars, and no card for an index without the figures', async () => {
  const d = data(), h = part((await load()).body, 'target');
  assert.equal((h.match(/class="tb-row[ "]/g) || []).length, 6);
  assert.ok(h.includes('Offensive fouls and the last 2 minutes of the 4th quarter are left out.'));
  d.target = null;
  d.parts.target = null;
  const p = await load('', { [INDEX]: d });
  assert.deepEqual(p.errors, []);
  assert.ok(!p.body.includes('id="target"') && part(p.body, 'size'));
});

test('the size of it: the nine in ten and the two extremes, or without them', async () => {
  const d = data(), h = part((await load()).body, 'size');
  assert.ok(h.includes('Nine in ten teams end a season with a balance worth between the two ends below.'));
  assert.ok(h.includes('Highest and lowest of any season'));
  assert.equal((h.match(/class="tb-row[ "]/g) || []).length, 5);
  d.low = [];
  const q = part((await load('', { [INDEX]: d })).body, 'size');
  assert.ok(!q.includes('Highest and lowest of any season'));
  assert.equal((q.match(/class="tb-row[ "]/g) || []).length, 3);
});

test('the newest season first in the picker, "so far" while it is open', async () => {
  const d = data(), p = await load();
  const options = [...p.body.matchAll(/<option value="(\d+)"( selected)?>([^<]*)</g)];
  assert.deepEqual(options.map(o => +o[1]), d.seasons);
  assert.equal(options[0][2], ' selected');
  assert.equal(options[0][3], seasonLabel(newest()) + (d.open ? ' so far' : ''));
  d.open = false;
  const q = await load('', { [INDEX]: d });
  assert.ok(!/so far/i.test(q.body + q.el('tb-table').innerHTML));
});

test('?season= opens a season and the picker keeps it in the address', async () => {
  const p = await load('?season=2014');
  assert.ok(p.asked.includes(teamFile(2014)));
  assert.match(p.body, /value="2014" selected/);
  assert.equal(teamRows(p).length, Object.keys(json(teamFile(2014)).teams).length);
  await pick(p, 2016);
  assert.equal(p.replaced.at(-1), 'the-bonus.html?season=2016');
  assert.ok(p.el('tb-table').innerHTML.includes(seasonLabel(2016)));
});

test('an unknown season opens the newest and says nothing wrong', async () => {
  for (const search of ['?season=1800', '?season=abc']) {
    const p = await load(search);
    assert.deepEqual(p.errors, []);
    assert.match(p.body, new RegExp('value="' + newest() + '" selected'));
    assert.equal(teamRows(p).length, teams(newest()));
    assert.ok(!/couldn/i.test(p.body + p.el('tb-table').innerHTML));
  }
});

test('a season file that does not load says so, and the picker goes on working', async () => {
  const p = await load('?season=2014', { [teamFile(2014)]: null });
  assert.ok(p.el('tb-table').innerHTML.includes('This season couldn\u2019t be loaded.'));
  assert.ok(part(p.body, 'price'));
  await pick(p, 2016);
  assert.equal(teamRows(p).length, Object.keys(json(teamFile(2016)).teams).length);
});

test('the index that does not load', async () => {
  const p = await load('', { [INDEX]: null });
  assert.ok(p.body.includes('Couldn&#39;t load the data'), p.body);
});

test('the team table: by balance, with range and about points, and the mark', async () => {
  const d = data(), p = await load('?season=2025'), rows = teamRows(p);
  const file = json(teamFile(2025));
  const codes = rows.map(r => r.match(/clubs\.html\?team=([A-Z]+)/)[1]);
  assert.equal(codes.length, Object.keys(file.teams).length);
  assert.deepEqual(codes.map(c => file.teams[c].net), codes.map(c => file.teams[c].net).sort((a, b) => b - a));
  assert.deepEqual(rows.map((r, i) => r.includes('Beyond chance') && codes[i]).filter(Boolean).sort(),
    codes.filter(c => file.teams[c].beyond).sort());
  assert.match(rows[0], /<a class="tb-chip" href="about\.html#the-bonus">/);
  const after = p.el('tb-table').innerHTML;
  assert.match(after, /can go to fewer teams than have a range clear of 0/);
  for (const [list, title] of [[d.high, 'highest'], [d.low, 'lowest']]) {
    assert.ok(p.body.includes(title), title);
    for (const r of list) assert.ok(p.body.includes('clubs.html?team=' + r.c + '&amp;season=' + r.s), r.c);
  }
});

test('a row a coach with a link, a dot a club and a line at the league\'s average', async () => {
  const d = data(), h = part((await load()).body, 'habit');
  assert.equal((h.match(/class="tb-coach"/g) || []).length, d.coaches.length);
  assert.equal((h.match(/class="tb-club-dot"/g) || []).length, d.coaches.reduce((n, c) => n + c.clubs.length, 0));
  assert.equal((h.match(/class="tb-zero"/g) || []).length, d.coaches.length);
  for (const c of d.coaches) assert.ok(h.includes('coaches.html?code=' + encodeURIComponent(c.k) + '"'), c.name);
});

test('markup in a coach\'s or a club\'s name stays text', async () => {
  const d = data();
  d.coaches[0].name = '<img src=x>';
  d.coaches[0].k = '"><em>';
  d.coaches[0].clubs[0].c = '<i>z</i>';
  d.high[0].c = '<u>q</u>';
  const file = json(teamFile(newest()));
  file.teams['<s>w</s>'] = file.teams[Object.keys(file.teams)[0]];
  const p = await load('', { [INDEX]: d, [teamFile(newest())]: file });
  const all = p.body + p.el('tb-table').innerHTML;
  assert.ok(!/<img src=x>|<em>|<i>z|<u>q|<s>w/.test(all));
  assert.ok(all.includes('&lt;img src=x&gt;') && all.includes('&lt;s&gt;w'));
});

test('a part that is null is left out, with no empty heading', async () => {
  const d = data();
  for (const key of Object.keys(d.parts)) d.parts[key] = null;
  d.lede = null;
  const p = await load('', { [INDEX]: d });
  assert.deepEqual(p.errors, []);
  assert.deepEqual(IDS.filter(id => p.body.includes(' id="' + id + '"')), ['teams']);
  assert.ok(!/<h2[^>]*><\/h2>/.test(p.body));
  assert.ok(!p.body.includes('share-btn'));
  assert.equal(teamRows(p).length, teams(newest()));
});

test('a button under each finding, ready at once', async () => {
  const d = data(), p = await load();
  for (const key of Object.keys(d.parts)) {
    assert.ok(part(p.body, key).includes('id="sc-' + key + '" aria-label="Download image: ' + esc(d.parts[key].title) + '"'), key);
    assert.equal(p.el('sc-' + key).hidden, false, key);
    assert.equal(p.el('sc-' + key).listeners.click.length, 1, key);
  }
});

test('a link to the teams scrolls there', async () => {
  const p = await load('', {}, { location: { search: '', hash: '#teams', pathname: '/the-bonus.html' } });
  assert.ok(p.el('teams').scrolls.length >= 1);
});

test('an index without fixed figures still shows the teams, without points and extremes', async () => {
  const d = data();
  // team_fouls.fixed([]) and its findings
  Object.assign(d, { span: null, fts: [], reach: null, value: [], limit: null, steps: [], line: null, spread: null, repeat: null,
    high: [], low: [], coaches: [], carry: null, lede: null, parts: { price: null, value: null, size: null, habit: null } });
  const p = await load('', { [INDEX]: d }), table = p.el('tb-table').innerHTML;
  assert.deepEqual(p.errors, []);
  assert.deepEqual(IDS.filter(id => p.body.includes(' id="' + id + '"')), ['teams']);
  assert.equal(teamRows(p).length, teams(newest()));
  const heads = [...table.matchAll(/<th scope="col">([^<]*)</g)].map(m => m[1]);
  assert.equal(heads.length, 6);
  assert.ok(!heads.includes('About points a game'));
  assert.equal((teamRows(p)[0].match(/<td>/g) || []).length, 5);
  assert.ok(!/Points are|highest balances|lowest balances|Finished seasons only|tb-duo/.test(p.body + table));
  assert.ok(table.includes('Balance = attacks') && table.includes('Beyond chance'));
  assert.ok(!/undefined|NaN|>null</.test(p.body + table));
});
