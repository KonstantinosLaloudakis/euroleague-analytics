const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');
const A = require('../../docs/how-players-age-core.js');

const SPEC = { page: 'how-players-age.html', body: 'pa-body' };
const FILE = 'aging.json';
const data = () => json(FILE);

const plotly = () => {
  const drawn = [];
  return { drawn, extra: { Plotly: { newPlot: (el, traces, layout) => drawn.push({ el, traces, layout }), react() {} } } };
};
const load = async (files, extra, search = '') => {
  const p = await open(SPEC, search, files, extra);
  await new Promise(r => setImmediate(r));   // charts wait for Plotly
  return p;
};
/* The file with a season being played: between a final and the next first game it has none, so the last row is made it. */
const playing = () => {
  const d = data();
  if (!d.current) d.current = d.rows.at(-1).s;
  return d;
};
const curveNote = body => /<p class="pa-note" id="pa-curve-note"( hidden)?>Each line is the difference/.exec(body);
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');

test('the real file: every title and text, seven charts and the sections', async () => {
  const stub = plotly(), d = data(), p = await load({}, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 7);
  for (const chart of stub.drawn) assert.equal(chart.el.hidden, false);
  assert.ok(p.body.includes(esc(d.lede)));
  for (const part of Object.values(d.parts)) {
    for (const text of [part.title, part.text, part.note].filter(Boolean)) assert.ok(p.body.includes(esc(text)), text);
  }
  assert.equal((p.body.match(/role="img" aria-label="[^"]+"/g) || []).length, 7);
  const clubs = d.clubs.s === d.current ? 'This season’s clubs by age' : 'Clubs by age in ' + seasonLabel(d.clubs.s);
  for (const heading of ['Youngest and oldest', 'The best scorer at every age', clubs, 'Every season']) {
    assert.ok(p.body.includes('>' + heading + '<'), heading);
  }
  assert.ok(p.body.includes('id="records"'));
  assert.ok(p.body.includes('about.html#how-players-age'));
  assert.ok(p.body.includes('Since 1991-92. Qualifying rounds are not counted. ' + d.unknown.players + ' players without a known birth date are left out.'));
  assert.equal((p.body.match(/class="pa-change"/g) || []).length, d.skills.length + 2 * d.eras.length);
  const rows = (p.body.split('id="pa-seasons"')[1] || '').match(/<th scope="row"/g);
  assert.equal(rows.length, d.rows.length);
  assert.ok(p.body.indexOf(seasonLabel(d.rows.at(-1).s), p.body.indexOf('id="pa-seasons"')) < p.body.indexOf(seasonLabel(d.rows[0].s), p.body.indexOf('id="pa-seasons"')));
});

test('without Plotly all texts and lists are there and nothing is thrown', async () => {
  const d = data(), p = await load();
  assert.deepEqual(p.errors, []);
  assert.ok(p.body.includes(esc(d.parts.eras.text)));
  assert.equal((p.body.match(/<figure class="pa-figure" id="pa-fig-\w+" hidden>/g) || []).length, 7);
  const oldest = d.by_age.at(-1);
  assert.ok(p.body.includes('code=' + oldest.c), 'best scorer links');
  assert.ok(p.body.includes('code=' + d.lists.play.young[0].c));
});

test('without the finding about the periods their part is left out', async () => {
  for (const eras of [data().eras.slice(0, 1), []]) {
    const d = data(), stub = plotly();
    d.eras = eras;
    d.parts.eras = null;
    const p = await load({ [FILE]: d }, stub.extra);
    assert.deepEqual(p.errors, []);
    assert.ok(!p.body.includes('id="pa-eras"'));
    assert.equal((p.body.match(/class="pa-change"/g) || []).length, d.skills.length);
    assert.equal(stub.drawn.length, 7);
    assert.ok(p.body.includes(esc(d.parts.skills.text)) && p.body.includes('id="records"'));
  }
});

test('the periods: minutes a game first, then points, each with its caption', async () => {
  const p = await load();
  const card = p.body.split('id="pa-eras"')[1].split('</section>')[0];
  const [, minutes, points] = card.split('<p class="pa-group">');
  assert.ok(minutes.startsWith('Change in minutes a game</p>'), minutes);
  assert.ok(points.startsWith('Change in points per minute</p>'), points);
  const d = data();
  for (const [group, kind] of [[minutes, 'eraMin'], [points, 'eras']]) {
    for (const row of A.changeRows(d, kind)) assert.ok(group.includes('>' + row.text + '<'), row.text);
  }
});

test('under both sets of bars: the falls are probably too large', async () => {
  const p = await load();
  for (const id of ['pa-skills', 'pa-eras']) {
    const card = p.body.split('id="' + id + '"')[1].split('</section>')[0];
    assert.ok(/<p class="pa-caption">[^<]*As in the charts above, the falls are probably too large\.[^<]*<\/p>/.test(card), id);
  }
});

test('two periods are not called three', async () => {
  const d = data();
  d.eras = d.eras.slice(1);
  const card = (await load({ [FILE]: d })).body.split('id="pa-eras"')[1].split('</section>')[0];
  assert.ok(card.includes('From 27 to 33, period by period.') && !card.includes('three'), card);
});

test('the charts by age say since when', async () => {
  const d = data();
  d.first = 2000;
  const p = await load({ [FILE]: d });
  assert.ok(p.body.includes('<figcaption>Minutes a game, since 2000-01</figcaption>'));
  assert.ok(p.body.includes('<figcaption>Points per minute, % of the league’s, since 2000-01</figcaption>'));
});

test('a file that does not load', async () => {
  const p = await load({ [FILE]: null });
  assert.ok(p.body.includes('Couldn&#39;t load the data'), p.body);
});

test('a name with markup is escaped', async () => {
  const d = data();
  d.lists.play.young[0].n = 'BAD<img src=x>, A';
  d.by_age[0].n = 'BAD<img src=y>, B';
  d.lede = '<i>x</i>';
  const p = await load({ [FILE]: d });
  assert.ok(!/<img src=[xy]/i.test(p.body) && !p.body.includes('<i>x</i>'));
  assert.ok(/&lt;img/i.test(p.body));
});

test('no season being played, and parts without a note or a sentence', async () => {
  const d = data(), stub = plotly();
  d.rows = d.rows.filter(r => r.s !== d.current);
  d.current = null;
  d.clubs = { s: d.rows.at(-1).s, rows: d.clubs.rows };
  for (const part of Object.values(d.parts)) part.note = null;
  delete d.parts.skills.text;
  const p = await load({ [FILE]: d }, stub.extra);
  assert.deepEqual(p.errors, []);
  assert.equal(stub.drawn.length, 7);
  assert.ok(!p.body.includes('so far') && !p.body.includes('this season') && !p.body.includes('This season'));
  assert.ok(p.body.includes('Clubs by age in ' + seasonLabel(d.clubs.s)));
  assert.ok(!p.body.includes('undefined') && !p.body.includes('>null<'));
});

test('the season being played: open dots and "so far"', async () => {
  const d = playing(), stub = plotly();
  const p = await load({ [FILE]: d }, stub.extra);
  assert.ok(p.body.includes('so far'));
  assert.ok(JSON.stringify(stub.drawn.map(c => c.traces)).includes('so far'));
});

test('a link opens its list', async () => {
  const d = data(), p = await load({}, {}, '?list=pts20&end=old');
  const rows = p.body.split('id="pa-rows"')[1].split('</table>')[0];
  assert.ok(rows.includes('code=' + d.lists.pts20.old[0].c));
  assert.match(p.body, /<option value="pts20" selected>/);
  assert.match(p.body, /id="pa-old" aria-pressed="true"/);
  const bad = await load({}, {}, '?list=zzz&end=x');
  assert.deepEqual(bad.errors, []);
  assert.ok(bad.body.split('id="pa-rows"')[1].includes('code=' + d.lists.play.young[0].c));
});

test('choosing a list or an end changes the rows and the address', async () => {
  const d = data(), p = await load({}, {}, '?x=1');
  p.el('pa-list').value = 'reb10';
  p.el('pa-list').listeners.change.forEach(fn => fn());
  assert.ok(p.el('pa-rows').innerHTML.includes('code=' + d.lists.reb10.young[0].c));
  assert.ok(p.el('pa-rows').innerHTML.includes('>Rebounds<'));
  assert.equal(p.replaced.at(-1), '/how-players-age.html?x=1&list=reb10#records');
  p.el('pa-old').listeners.click.forEach(fn => fn());
  assert.ok(p.el('pa-rows').innerHTML.includes('code=' + d.lists.reb10.old[0].c));
  assert.equal(p.replaced.at(-1), '/how-players-age.html?x=1&list=reb10&end=old#records');
  assert.equal(p.el('pa-old').attrs['aria-pressed'], 'true');
  assert.equal(p.el('pa-young').attrs['aria-pressed'], 'false');
});

const listOf = p => p.body.split('id="pa-rows"')[1].split('</table>')[0];

test('a SuproLeague game says so, a game of this season is marked', async () => {
  const d = playing();
  assert.match(listOf(await load({ [FILE]: d }, {}, '?list=pts20')), /2000-01 SuproLeague/);
  d.lists.play.young[0].s = d.current;
  d.lists.play.young[1].s = d.current - 1;
  const rows = listOf(await load({ [FILE]: d })).split('<tr>');
  assert.ok(rows[2].includes('this season') && !rows[3].includes('this season'));
});

test('the best scorer\'s line: the least games from the file, and no qualifying rounds', async () => {
  const d = data();
  d.min_games = 7;
  const p = await load({ [FILE]: d });
  assert.ok(p.body.includes('at least 7 games. Age on 1 October. Qualifying rounds are not counted.'));
});

test('players without a birth date: one, several, none', async () => {
  const said = async players => {
    const d = data();
    d.unknown.players = players;
    return /Qualifying rounds are not counted\.( [^<]*left out\.)?<\/p>/.exec((await load({ [FILE]: d })).body.split('id="pa-rows"')[1])[1];
  };
  assert.equal(await said(1), ' 1 player without a known birth date is left out.');
  assert.equal(await said(2), ' 2 players without a known birth date are left out.');
  assert.equal(await said(0), undefined);
});

test('the note about lines and bands comes with the charts', async () => {
  const p = await load();
  assert.equal(curveNote(p.body)[1], ' hidden');
  assert.match(p.body, /id="pa-curve-note" hidden>[^<]* How big the rise at the youngest ages is depends on the method\.<\/p>/);
  const q = await load({}, plotly().extra);
  assert.equal(q.el('pa-curve-note').hidden, false);
});

test('the subtitle says since when, as the data does', async () => {
  const d = data();
  assert.equal((await load()).el('pa-since').textContent, ' since ' + seasonLabel(d.first));
});

test('a link to the lists scrolls to them', async () => {
  const p = await load({}, { location: { search: '', hash: '#records', pathname: '/how-players-age.html' } });
  assert.ok(p.el('records').scrolls.length >= 1);
});

test('a narrow chart has fewer seasons under it, so that they stay apart', async () => {
  const stub = plotly(), d = data();
  await load({}, stub.extra);   // the stand-in boxes have no width: taken as a phone's
  const avg = stub.drawn[0];
  const every8 = d.rows.filter(r => r.s !== d.current).filter((_, i) => i % 8 === 0).map(r => seasonLabel(r.s));   // chartSpec's ticks
  assert.ok(296 / every8.length < 64, 'enough seasons for the ticks to be thinned');
  assert.deepEqual(avg.layout.xaxis.tickvals, every8.filter((_, i) => i % 2 === 0));
  assert.deepEqual(avg.layout.xaxis.ticktext, avg.layout.xaxis.tickvals);
});

const BUTTONS = ['older', 'shares', 'peak', 'skills', 'eras'];
const shown = p => BUTTONS.filter(k => p.el('sc-' + k) && !p.el('sc-' + k).hidden);
const section = (p, id) => p.body.split('id="' + id + '"')[1].split('</section>')[0];

test('a button under every finding, those of the charts once the charts are drawn', async () => {
  const d = data(), without = await load();
  assert.deepEqual(shown(without), ['skills', 'eras']);
  const p = await load({}, plotly().extra);
  assert.deepEqual(shown(p), BUTTONS);
  for (const key of BUTTONS) {
    const html = section(p, 'pa-' + key);
    assert.ok(html.includes('id="sc-' + key + '" aria-label="Download image: ' + esc(d.parts[key].title) + '"'), key);
    assert.ok(html.trimEnd().endsWith('Download image</button>'), key);
    assert.equal(p.el('sc-' + key).listeners.click.length, 1, key);
  }
});

test('a finding that is missing has no button', async () => {
  const d = data();
  d.parts.older = null;
  d.parts.eras = null;
  const p = await load({ [FILE]: d }, plotly().extra);
  assert.deepEqual(p.errors, []);
  assert.deepEqual(shown(p), ['shares', 'peak', 'skills']);
});
