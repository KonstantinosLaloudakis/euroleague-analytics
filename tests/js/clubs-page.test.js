/* The Clubs page as a whole (page-harness.js). No number of the current season is pinned. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const { DOCS, json, open: openPage } = require('./page-harness.js');

const open = (search, files) => openPage({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, search, files);

const heads = html => [...html.matchAll(/<h2 id="([^"]+)"/g)].map(m => m[1]);
/* The card with this heading id, up to the next card. */
const cardOf = (html, id) => (html.split(/(?=<section )/).find(s => s.includes('<h2 id="' + id + '"')) || '');

/* ── Addresses ────────────────────────────────────────────────── */

test('no team: the list of all clubs', async () => {
  const p = await open('');
  assert.equal(p.title, 'Clubs');
  assert.deepEqual(heads(p.body), ['cl-list-h']);
  assert.match(p.body, new RegExp('All ' + json('clubs/index.json').clubs.length + ' clubs'));
  assert.match(p.el('cl-list').innerHTML, /clubs\.html\?team=OLY"/);
});

test('an unknown club: a message with a way back, and no request for its file', async () => {
  for (const q of ['?team=XXX', '?team=%3Cb%3E', '?team=XXX&season=2012']) {
    const p = await open(q);
    assert.equal(p.title, 'Club not found', q);
    assert.match(p.body, /We don’t have this club[\s\S]*href="clubs\.html"/);
    assert.deepEqual(p.asked.filter(f => /^clubs\/(?!index)/.test(f)), []);
    assert.deepEqual(p.errors, []);
  }
});

test('a mistyped season or one the club did not play: a message with a way back, and no request for its file', async () => {
  for (const q of ['?team=OLY&season=2012-13', '?team=OLY&season=1989', '?team=ORL&season=2012']) {
    const p = await open(q);
    assert.equal(p.sub, 'Season not found', q);
    assert.match(p.body, /We don’t have this season/);
    assert.match(p.body, new RegExp('href="clubs\\.html\\?team=' + q.slice(6, 9) + '"'));
    assert.deepEqual(p.asked.filter(f => /^clubs\/[A-Z]+\//.test(f)), []);
    assert.deepEqual(p.errors, []);
  }
});

test('a lower-case team opens the club, with a season its season page', async () => {
  const club = await open('?team=oly');
  assert.equal(club.title, 'Olympiacos');
  assert.ok(heads(club.body).includes('cl-seasons-h'));
  const season = await open('?team=oly&season=2012');
  assert.equal(season.title, 'Olympiacos 2012-13');
  assert.equal(season.docTitle, 'Olympiacos 2012-13 — EuroLeague Analytics');
  assert.ok(!heads(season.body).includes('cl-seasons-h'));
});

test('a file that does not load shows the load error', async () => {
  for (const [q, f] of [['', 'clubs/index.json'], ['?team=OLY', 'clubs/OLY.json'], ['?team=OLY&season=2012', 'clubs/OLY/2012.json']]) {
    const p = await open(q, { [f]: null });
    assert.match(p.body, /Couldn&#39;t load the data/, q);
    assert.equal(p.errors.length, 1);
    assert.equal(/class="cl-back" href="clubs\.html\?team=OLY">&larr; Olympiacos</.test(p.body), q.includes('season'), q);
  }
});

/* ── Club page ────────────────────────────────────────────────── */

test('a one-season club: no best seasons, no chart, no empty card', async () => {
  const p = await open('?team=ORL');
  assert.deepEqual(heads(p.body).filter(h => h === 'cl-best-h'), []);
  assert.doesNotMatch(p.body, /id="cl-chart"|class="cl-legend"|class="cl-best"/);
  assert.match(cardOf(p.body, 'cl-seasons-h'), /clubs\.html\?team=ORL&amp;season=2009/);
  for (const id of heads(p.body)) {
    if (id !== 'cl-leaders-h') assert.match(cardOf(p.body, id), /<(td|li)[ >]/, id);
  }
  assert.match(p.el('cl-leaders').innerHTML, /<td/);
  const big = await open('?team=OLY');   // the same checks do find them on a big club's page
  assert.ok(heads(big.body).includes('cl-best-h'));
  assert.match(big.body, /id="cl-chart"/);
});

test('season table: all coaches, and for phones the main one with how many more', async () => {
  const p = await open('?team=PAN');
  const r = json('clubs/PAN.json').seasons.find(s => s.season === 2022);
  const tr = cardOf(p.body, 'cl-seasons-h').split('<tr>').find(t => t.includes('season=2022'));
  for (const c of r.coaches) assert.ok(tr.includes('coaches.html?code=' + c.code), c.name);
  assert.match(tr, /class="cl-names cl-coach-all"[\s\S]*class="cl-coach-main"[\s\S]*and 1\u00a0more<\/span>/);
  const one = cardOf(p.body, 'cl-seasons-h').split('<tr>').find(t => t.includes('season=2010"'));
  assert.doesNotMatch(one, /cl-coach-main/);
});

test('club records print the score only where the value is not the score', async () => {
  const p = await open('?team=OLY'), rec = json('clubs/OLY.json').records;
  const li = cardOf(p.body, 'cl-records-h').split('<li>');
  const of = label => li.find(x => x.includes('>' + label + '<'));
  assert.match(of('Fewest points allowed'), new RegExp('>' + rec.fewest_allowed.score.join('–') + ' vs '));
  assert.match(of('Biggest win'), />vs /);
});

/* ── Best team games ──────────────────────────────────────────── */

const FINAL_FOUR = 'Final Four games count only under All: they are played on neutral ground.';
/* The rows of the part, by label. */
const bestRow = (html, label) => html.split('<li>').slice(1).find(x => x.includes('class="what">' + label + '<'));
const labels = html => [...html.matchAll(/class="what">([^<]+)</g)].map(m => m[1]);
/* A club file with these best games under All and Home. */
const withGames = (all, home) => {
  const c = json('clubs/OLY.json');
  c.records.team_games = { all, home, away: {} };
  return { 'clubs/OLY.json': c };
};
const G = o => Object.assign({ v: 30, n: 1, season: 2012, gamecode: 253, date: '2013-05-12', opp: 'MAD', home: true, score: [100, 88], ot: 0 }, o);

test('best team games: after the two lists, All chosen, "Most points" only there', async () => {
  const p = await open('?team=OLY');
  const card = cardOf(p.body, 'cl-records-h');
  assert.ok(card.indexOf('>Best team games</h3>') > card.indexOf('<h3>Players</h3>'));
  assert.doesNotMatch(card, />Most points</);
  assert.match(card, /role="group" aria-label="Venue"/);
  for (const [venue, label, on] of [['all', 'All', 'true'], ['home', 'Home', 'false'], ['away', 'Away', 'false']]) {
    assert.match(card, new RegExp('<button type="button" class="cl-btn" id="cl-tg-' + venue + '" aria-pressed="' + on + '">' + label + '</button>'));
  }
  const part = card.slice(card.indexOf('>Best team games<'));
  const best = json('clubs/OLY.json').records.team_games.all;
  assert.deepEqual(labels(part), ['Points', 'Rebounds', 'Assists', 'Three-pointers', 'Steals', 'Blocks', 'PIR']);
  assert.match(bestRow(part, 'Points'), new RegExp('>' + best.pts.score.join('–') + ' vs '));
  assert.match(bestRow(part, 'Assists'), new RegExp('class="val">' + best.ast.v + '<[\\s\\S]*>vs '));
  assert.match(bestRow(part, 'Assists'), /href="finder\.html\?who=team&amp;team=OLY&amp;sort=ast:desc" aria-label="All games sorted by Assists">All games</);
  assert.ok(!part.includes(FINAL_FOUR));
  assert.doesNotMatch(card, /undefined|NaN/);
});

test('best team games: ties and overtimes are said only where there are any', async () => {
  const p = await open('?team=OLY', withGames({ pts: G({ ot: 1 }), reb: G({ n: 2, ot: 2 }), ast: G() }, {}));
  const part = cardOf(p.body, 'cl-records-h').split('>Best team games<')[1];
  assert.match(bestRow(part, 'Points'), />100–88 vs Real Madrid, 12 May 2013, OT</);
  assert.match(bestRow(part, 'Rebounds'), />vs Real Madrid, 12 May 2013, 2 OT<[\s\S]*>and 1 more</);
  assert.match(bestRow(part, 'Assists'), />vs Real Madrid, 12 May 2013<\/a>/);
  assert.doesNotMatch(bestRow(part, 'Points') + bestRow(part, 'Assists'), /more/);
  assert.match(bestRow(part, 'Points'), /href="replay\.html\?season=2012&amp;game=253"/);
});

test('best team games: Home redraws the part only, with its own rows and links', async () => {
  const p = await open('?team=OLY', withGames({ ast: G({ v: 40 }) }, { ast: G({ v: 33 }) }));
  p.el('cl-body').innerHTML += '<!-- kept -->';
  p.el('cl-tg-home').listeners.click[0]();
  const home = p.el('cl-tg').innerHTML;
  assert.match(bestRow(home, 'Assists'), /class="val">33<[\s\S]*team=OLY&amp;ha=home&amp;sort=ast:desc/);
  assert.ok(home.includes(FINAL_FOUR));
  assert.deepEqual(['all', 'home', 'away'].map(v => p.el('cl-tg-' + v).attrs['aria-pressed']), ['false', 'true', 'false']);
  assert.match(p.el('cl-body').innerHTML, /<!-- kept -->$/);   // the buttons stay, so the pressed one keeps the focus
  p.el('cl-tg-all').listeners.click[0]();
  assert.match(p.el('cl-tg').innerHTML, /class="val">40</);
  assert.ok(!p.el('cl-tg').innerHTML.includes(FINAL_FOUR));
});

test('best team games: a club file without them shows no new part', async () => {
  for (const games of [undefined, {}]) {
    const c = json('clubs/OLY.json');
    c.records.team_games = games;
    const p = await open('?team=OLY', { 'clubs/OLY.json': c });
    const card = cardOf(p.body, 'cl-records-h');
    assert.doesNotMatch(card, /Best team games|cl-tg|undefined/);
    assert.match(card, /FIBA’s games have no PIR\./);
    assert.deepEqual(p.errors, []);
  }
});

test('best team games: the limits of FIBA’s seasons and of the SuproLeague, only where the club has them', async () => {
  const fiba = 'FIBA’s games have no blocks and no PIR, and their team rebounds add up the players’ figures, so they are slightly low.';
  const supro = 'The SuproLeague’s games have no PIR, and their team rebounds add up the players’ figures, so they are slightly low.';
  const clubs = json('clubs/index.json').clubs.map(c => json('clubs/' + c.c + '.json'));
  const has = (c, test) => c.seasons.some(test);
  const old = r => r.season < 2000, s = r => r.comp === 'S';
  const picks = [clubs.find(c => has(c, old) && !has(c, s)), clubs.find(c => has(c, s) && !has(c, old) && c.code !== 'SIE'), clubs.find(c => !has(c, s) && !has(c, old))];
  for (const c of picks) {
    const card = cardOf((await open('?team=' + c.code)).body, 'cl-records-h');
    assert.equal(card.includes(fiba), has(c, old), c.code);
    assert.equal(card.includes(supro), has(c, s), c.code);
    assert.equal(card.split('games have no').length - 1, has(c, old) + has(c, s), c.code);   // said once
  }
});

test('best team games: a season without team figures is said to count only for points, with the reason', async () => {
  const lead = async code => /<p class="cl-lead">(.*?)<\/p>/.exec(cardOf((await open('?team=' + code)).body, 'cl-records-h'))[1];
  const gap = (season, why) => 'The ' + season + ' season counts only for points in the best team games: ' + why + '.';
  assert.ok((await lead('PAN')).endsWith(gap('1993-94', 'FIBA has no figures for one of the club’s players')));
  assert.ok((await lead('BAR')).endsWith(gap('1996-97', 'FIBA has no figures for Ramon Rivas, one of the club’s players')));
  assert.doesNotMatch(await lead('MAD'), /counts only for points/);
  // every such season there is, from the club files
  for (const { c: code } of json('clubs/index.json').clubs) {
    const gaps = json('clubs/' + code + '.json').seasons.filter(r => r.incomplete);
    if (!gaps.length) continue;
    const text = await lead(code);
    for (const r of gaps) assert.ok(text.includes(gap(r.season + '-' + String(r.season + 1).slice(-2), r.incomplete)), code);
  }
});

test('best team games: Siena\u2019s SuproLeague season counts only for points, and none of its rebounds are added up', async () => {
  const card = cardOf((await open('?team=SIE')).body, 'cl-records-h');
  assert.ok(card.includes('The SuproLeague’s games have no PIR. The 2000-01 SuproLeague season counts only for points in the best team games: '
    + 'the game logs of Ron Rowan of Siena are missing.'));
  assert.doesNotMatch(card, /slightly low|add up the players/);
});

test('best team games: no part, so nothing about which seasons count in it', async () => {
  const c = json('clubs/PAN.json');
  c.records.team_games = {};
  assert.doesNotMatch(cardOf((await open('?team=PAN', { 'clubs/PAN.json': c })).body, 'cl-records-h'), /counts only for points/);
});

test('games without a known coach are explained on the club and the season page, only there', async () => {
  const note = 'The coach of 1 of the club’s 14 games is not known, so the coach’s record has fewer games than the club’s.';
  for (const q of ['?team=ROA', '?team=ROA&season=2007']) assert.ok((await open(q)).body.includes(note), q);
  for (const q of ['?team=OLY&season=2012', '?team=CSK&season=2021']) assert.doesNotMatch((await open(q)).body, /not known/, q);
  // a club still playing can have a game without a coach any day, so its total is set here
  // FIBA's seasons name no coaches, and their games are not among the unknown ones
  const c = json('clubs/OLY.json'), unnamed = c.seasons.filter(r => r.season < 2000).reduce((n, r) => n + r.gp, 0);
  const known = c.coaches.reduce((n, x) => n + x.gp, 0) + unnamed;
  c.totals.gp = known;
  assert.doesNotMatch((await open('?team=OLY', { 'clubs/OLY.json': c })).body, /not known/);
  c.totals.gp = known + 2;
  assert.ok((await open('?team=OLY', { 'clubs/OLY.json': c })).body.includes('The coach of 2 of the club’s ' + (known - unnamed + 2) + ' games is not known'));
});

/* ── Team-season page ─────────────────────────────────────────── */

const SECTIONS = ['cl-roster-h', 'cl-stats-h', 'cl-lineups-h', 'cl-games-h'];

test('team-season: header, sections in order, links', async () => {
  const p = await open('?team=OLY&season=2012');
  const d = json('clubs/OLY/2012.json');
  assert.match(p.el('cl-lineups').innerHTML, /<h2 id="cl-lineups-h"/);
  assert.equal(p.el('cl-lineups').hidden, false);
  const at = ['cl-tiles', 'id="cl-roster-h"', 'id="cl-stats-h"', 'id="cl-rotation"', 'id="cl-lineups"', 'id="cl-games-h"'].map(x => p.body.indexOf(x));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at.slice().sort((a, b) => a - b), at);
  assert.match(p.body, /Champions/);
  for (const href of ['clubs.html?team=OLY"', 'clubs.html?team=OLY&amp;season=2011"', 'clubs.html?team=OLY&amp;season=2013"', 'coaches.html?code=001869"',
    'series.html?season=2012&amp;id=qf4"', 'series.html?season=2012&amp;id=final"', 'replay.html?season=2012&amp;game=253"', 'clubs.html?team=MAD&amp;season=2012"', 'about.html#clubs"']) {
    assert.ok(p.body.includes('href="' + href), href);
  }
  assert.equal(cardOf(p.body, 'cl-roster-h').split('<tr').length - 2, d.roster.length);
  assert.equal(cardOf(p.body, 'cl-games-h').split('<tr').length - 2, d.games.length);
  assert.doesNotMatch(p.body, /annulled|undefined|NaN|null/);
  assert.equal(p.el('cl-rotation').hidden, false);
  assert.equal(p.el('cl-rotation').querySelector('.rh-season'), null);
  assert.equal(p.el('cl-rotation').querySelector('.rh-extra'), null);
  assert.deepEqual(p.errors, []);
});

test('2021-22: every club has the annulled note on rotation and lineups, and its annulled games struck through', async () => {
  const seasons = json('lineups/2021.json').fiveman.map(l => l.team);
  const clubs = fs.readdirSync(path.join(DOCS, 'data/clubs')).filter(c => fs.existsSync(path.join(DOCS, 'data/clubs', c, '2021.json')));
  assert.equal(clubs.length, 18);
  for (const c of clubs) {
    const p = await open('?team=' + c + '&season=2021');
    assert.equal(p.el('cl-rotation').hidden, false, c);
    assert.equal(p.el('cl-rotation').querySelector('.rh-extra').textContent, 'Includes games that were later annulled.', c);
    if (seasons.includes(c)) assert.match(p.el('cl-lineups').innerHTML, /Includes games that were later annulled\./, c);
    else assert.equal(p.el('cl-lineups').hidden, true, c);
    const games = cardOf(p.body, 'cl-games-h'), d = json('clubs/' + c + '/2021.json');
    assert.equal((games.match(/<small>Annulled<\/small>/g) || []).length, d.games.filter(g => g.void).length, c);
    assert.equal((games.match(/class="void"/g) || []).length, d.games.filter(g => g.void).length, c);
    assert.match(games, /<s>\d+–\d+<\/s>/);
    assert.match(cardOf(p.body, 'cl-roster-h'), /annulled/, c);   // player totals keep those games
  }
});

test('season page: the rotation card has a heading of the same level as its neighbours, the roster says how it is ordered', async () => {
  const p = await open('?team=OLY&season=2012');
  assert.match(p.el('cl-rotation').innerHTML, /<h2>Rotation<\/h2>/);
  assert.match(cardOf(p.body, 'cl-roster-h'), /Averages per game, most total minutes first\./);
});

test('an expelled club: said in the head and the notes, no rank anywhere', async () => {
  const p = await open('?team=CSK&season=2021');
  assert.match(p.body, /Expelled, results annulled/);
  assert.match(p.body, /The league expelled CSKA Moscow/);
  assert.doesNotMatch(p.body, /\d(st|nd|rd|th) of |best of |of null/);
  assert.doesNotMatch(p.body, /Next season/);
});

test('a penalty is explained next to the record', async () => {
  const p = await open('?team=PAN&season=2022');
  assert.match(p.body, /took two wins off Panathinaikos/);
  assert.ok(p.body.indexOf('took two wins off') < p.body.indexOf('cl-roster-h'));
});

test('a player who also played for another club: impact marked as a season total', async () => {
  const p = await open('?team=ZAL&season=2023');
  const shared = json('clubs/ZAL/2023.json').roster.filter(r => r.shared && r.impact != null);
  assert.ok(shared.length);
  const roster = cardOf(p.body, 'cl-roster-h');
  assert.equal((roster.match(/<small>season total<\/small>/g) || []).length, shared.length * 2);
  assert.match(roster, /also played for another club/);
  const d = json('clubs/ZAL/2023.json');
  d.roster.forEach(r => { r.shared = false; });
  const none = await open('?team=ZAL&season=2023', { 'clubs/ZAL/2023.json': d });
  assert.doesNotMatch(none.body, /season total|also played for another club/);
});

test('no lineups, or lineups or rotation that fail to load: only that card is missing', async () => {
  const at = '?team=OLY&season=2012';
  const cases = [
    [{ 'lineups/2012.json': null }, 'cl-lineups'], [{ 'lineups/2012.json': { fiveman: [] } }, 'cl-lineups'], [{ 'lineups/2012.json': {} }, 'cl-lineups'],
    [{ 'rotations/teams/2012.json': null }, 'cl-rotation'], [{ 'rotations/teams/2012.json': { teams: {} } }, 'cl-rotation'], [{ 'rotations/teams/index.json': null }, 'cl-rotation'],
  ];
  for (const [files, id] of cases) {
    const p = await open(at, files), other = id === 'cl-lineups' ? 'cl-rotation' : 'cl-lineups', what = JSON.stringify(files);
    assert.equal(p.el(id).hidden, true, what);
    assert.equal(p.el(other).hidden, false, what);
    assert.ok(heads(p.body).includes('cl-games-h'), what);
    assert.doesNotMatch(p.body, /Couldn&#39;t load/);
    assert.deepEqual(p.errors, [], what);
  }
});

test('names from the data are escaped', async () => {
  const d = json('clubs/OLY/2012.json'), bad = '<img src=x>';
  d.roster[0].name = bad;
  d.row.coaches[0].name = bad;
  d.games[0].opp = bad;
  const l = json('lineups/2012.json');
  l.fiveman.find(x => x.team === 'OLY').players[0] = bad;
  l.fiveman = l.fiveman.filter(x => x.team === 'OLY').slice(0, 1);
  const p = await open('?team=OLY&season=2012', { 'clubs/OLY/2012.json': d, 'lineups/2012.json': l });
  assert.doesNotMatch(p.body + p.el('cl-lineups').innerHTML, /<img src=x>/i);
});

test('one name per player: rotation and lineups use the roster\'s', async () => {
  const cases = [['OLY', 2012, 'MANTZARIS', /Evangelos|E\. Mantzaris/, 'V. Mantzaris'], ['ULK', 2015, 'MUHAMMED', /Dixon/, 'A. Muhammed']];
  for (const [team, season, surname, wrong, short] of cases) {
    const p = await open('?team=' + team + '&season=' + season);
    const man = json('clubs/' + team + '/' + season + '.json').roster.find(r => r.name.startsWith(surname));
    const rot = p.el('cl-rotation').querySelector('.rh-grid').innerHTML, lin = p.el('cl-lineups').innerHTML;
    assert.doesNotMatch(rot + lin, wrong);
    assert.match(rot, new RegExp('player\\.html\\?code=' + man.code + '"'));
    assert.ok(lin.includes('href="player.html?code=' + man.code + '">' + short + '</a>'), short);
  }
});

test('lineups still show without the rotation file; a name that fits nobody stays plain', async () => {
  const p = await open('?team=OLY&season=2012', { 'rotations/teams/2012.json': null });
  assert.equal(p.el('cl-lineups').hidden, false);
  assert.match(p.el('cl-lineups').innerHTML, /player\.html\?code=JUO">V\. Spanoulis<\/a>/);
  assert.match(p.el('cl-lineups').innerHTML, /[ >]E\. Mantzaris[,<]/);
  assert.doesNotMatch(p.el('cl-lineups').innerHTML, />E\. Mantzaris<\/a>/);
});

test('fewer charted games than played: the rotation card says how many, also next to the annulled note', async () => {
  const games = (t, s) => [json('rotations/teams/' + s + '.json').teams[t].games, json('clubs/' + t + '/' + s + '.json').games.length];
  const [n, of] = games('PAR', 2009);
  assert.ok(n < of);
  const par = (await open('?team=PAR&season=2009')).el('cl-rotation');
  assert.match(par.querySelector('.rh-games').textContent, new RegExp('^Covers ' + n + ' of ' + of + ' games\\.'));
  assert.equal(par.querySelector('.rh-extra'), null);

  const file = json('rotations/teams/2021.json');
  const all = (await open('?team=BAR&season=2021')).el('cl-rotation');
  assert.deepEqual(games('BAR', 2021), [39, 39]);   // annulled games are charted too
  assert.equal(all.querySelector('.rh-games'), null);
  file.teams.BAR.games = 38;
  const both = (await open('?team=BAR&season=2021', { 'rotations/teams/2021.json': file })).el('cl-rotation');
  assert.match(both.querySelector('.rh-games').textContent, /^Covers 38 of 39 games\. For the other one, /);
  assert.equal(both.querySelector('.rh-extra').textContent, 'Includes games that were later annulled.');
});

test('the latest season opens for a club that played it', async () => {
  const idx = json('clubs/index.json');   // `season` is the latest with games: `current` is empty between the rollover and the first one
  const p = await open('?team=' + idx.clubs.find(c => c.l === idx.season).c + '&season=' + idx.season);
  assert.deepEqual(heads(p.body), SECTIONS.filter(s => s !== 'cl-lineups-h'));
  assert.doesNotMatch(p.body, /undefined|NaN|null/);
  assert.deepEqual(p.errors, []);
});

test('only a club with a game this season links to its Team page and marks its players', async () => {
  const club = json('clubs/OLY.json'), index = json('clubs/index.json');
  club.active = true;
  club.leaders.gp[0].l = index.season;
  const at = current => open('?team=OLY', { 'clubs/OLY.json': club, 'clubs/index.json': { ...index, current } });
  const now = await at(['OLY']);
  assert.match(now.body, /href="team\.html\?team=OLY">This season/);
  assert.match(now.el('cl-leaders').innerHTML, /Played this season/);
  for (const current of [[], ['PAN']]) {
    const p = await at(current);
    assert.doesNotMatch(p.body, /team\.html\?team=/, String(current));
    assert.doesNotMatch(p.el('cl-leaders').innerHTML, /Played this season/, String(current));
    assert.deepEqual(p.errors, []);
  }
});


/* ── Local players ────────────────────────────────────────────── */

test('team-season: the share of local players, with a link to the club on Local Players', async () => {
  const at = '?team=OLY&season=2012', file = 'local_players/index.json';
  const index = { open: null, clubs: [{ s: 2012, t: 'OLY', b: 0.526, k: 1, of: 20 }, { s: 2012, t: 'PAN', b: 0.1, k: 2, of: 20 }] };
  const p = await open(at, { [file]: index });
  assert.match(p.body, /<p class="cl-note" id="cl-local" hidden><\/p>/);
  assert.equal(p.el('cl-local').hidden, false);
  assert.equal(p.el('cl-local').innerHTML, '<a class="cl-link" href="local-players.html?season=2012&amp;team=OLY#club">Local players: 53% of minutes, 1st of 20 &rarr;</a>');
  const running = await open(at, { [file]: Object.assign({}, index, { open: 2012 }) });
  assert.match(running.el('cl-local').innerHTML, />Local players: 53% of minutes, 1st of 20 so far &rarr;<\/a>/);
  assert.match((await open(at)).el('cl-local').innerHTML, />Local players: .* of minutes, \d+\w\w of \d+ &rarr;</);   // the real file
});

test('team-season without the Local Players file, or without the club’s row: no line, no error', async () => {
  const file = 'local_players/index.json';
  for (const index of [null, {}, { open: null, clubs: [{ s: 2012, t: 'PAN', b: 0.1, k: 2, of: 20 }] }]) {
    const p = await open('?team=OLY&season=2012', { [file]: index });
    assert.equal(p.el('cl-local').hidden, true, JSON.stringify(index));
    assert.equal(p.el('cl-local').innerHTML, '');
    assert.deepEqual(p.errors, []);
  }
});
