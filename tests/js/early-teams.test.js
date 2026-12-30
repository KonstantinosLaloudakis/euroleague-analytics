/* The team pages with the seasons since 2000-01: Playoff Series, Clubs, Coaches and Seasons. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { DOCS, json, open } = require('./page-harness.js');
const S = require('../../docs/series-core.js');
const C = require('../../docs/clubs-core.js');
const Co = require('../../docs/coaches-core.js');
const N = require('../../docs/seasons-core.js');
const { createTeamLogos } = require('../../docs/team-logos.js');
const { createPlayerLinks } = require('../../docs/player-links.js');

const series = (q, files) => open({ page: 'series.html', body: 'series-root', title: 'sr-back', sub: 'sr-back' }, q, files);
const clubs = (q, files) => open({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q, files);
const coaches = (q, files) => open({ page: 'coaches.html', body: 'co-body', title: 'co-title', sub: 'co-sub' }, q, files);
const seasons = (q, files) => open({ page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' }, q, files);
const text = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const NOTE = '2000-01 had no Final Four: its two losing semifinalists are counted in that column.';
const names = c => ({ VIR: 'Virtus Bologna', BAS: 'Baskonia' }[c] || c);

/* ---------- Playoff Series ---------- */

test('series: r1 to r8 are ids, r0 and r9 are not', () => {
  for (let i = 1; i <= 8; i++) assert.equal(S.parseState('?id=r' + i).id, 'r' + i);
  for (const id of ['r0', 'r9', 'r10', 'r']) assert.equal(S.parseState('?id=' + id).id, '', id);
});

test('series: the round of 16 comes last, and only when there is one', () => {
  const g = S.groups(json('series/2000.json').series);
  assert.deepEqual(g.map(x => [x.title, x.cards.length]), [['Final', 1], ['Semifinals', 2], ['Quarterfinals', 4], ['Round of 16', 8]]);
  assert.ok(!S.groups(json('series/2012.json').series).some(x => x.title === 'Round of 16'));
});

test('series: the champion of 2000-01 won a series, and no series of it names a Final Four', () => {
  const all = json('series/2000.json').series;
  assert.equal(S.champion(all, names).text, 'Virtus Bologna beat Baskonia 3-2 in the final');
  for (const id of ['sf1', 'sf2', 'final']) assert.doesNotMatch(S.formatTxt(all[id]), /Final Four/);
});

test('series: meetings name the Top 16 only for seasons that had one', () => {
  assert.equal(S.meetingsTitle(2000), 'Regular-season meetings');
  assert.match(S.meetingsNone(2000), /regular season\.$/);
  assert.match(S.meetingsTitle(2001), /Top 16/);
});

test('series page 2000-01: list, a round of 16 series and the final, no Replay anywhere', async () => {
  const list = await series('?season=2000');
  assert.match(list.body, />Round of 16<\/h2>/);
  const r3 = await series('?season=2000&id=r3');
  assert.match(r3.el('series-hero').innerHTML, /Round of 16/);
  const final = await series('?season=2000&id=final');
  const games = final.el('series-timeline').innerHTML, earlier = final.el('series-h2h').innerHTML;
  assert.match(games, />Final<\/div>/);
  assert.match(earlier, /Regular-season meetings/);
  assert.match(earlier, /series-h2h-card/);
  assert.doesNotMatch(games + earlier, /replay\.html|Watch replay/);
  assert.deepEqual([list.errors, r3.errors, final.errors], [[], [], []]);
});

test('series page: an unknown series of an old season is a plain not found', async () => {
  const p = await series('?season=2001&id=r3');
  assert.match(p.body, /Series not found/);
  const old = await series('?season=1989');
  assert.match(old.body, /We don’t have these playoffs[\s\S]*since 1991-92/);
});

/* ---------- Clubs ---------- */

test('clubs: finish words of 2000-01', () => {
  assert.equal(C.finishText('ff', 'ff', 2000), 'Semifinals');
  assert.equal(C.finishText('ts', 'ts', 2000), 'Round of 16');
  assert.equal(C.finishText('po', 'po', 2000), 'Quarterfinals');
  assert.equal(C.finishText('po', 'po', 2001), 'Playoffs');
  assert.equal(C.finishText('ff', 'ff', 2001), 'Final Four');
  assert.equal(C.finishText('ff'), 'Final Four');
});

test('clubs: tiles of 2000-01 do not speak of a Final Four', () => {
  const row = json('clubs/VIR/2000.json').row;
  assert.equal(C.seasonTiles(row).find(t => t.label.startsWith('Playoffs')).small, '');
  assert.equal(C.seasonTiles({ ...row, season: 2001 }).find(t => t.label.startsWith('Playoffs')).small, 'Final Four included');
  const playoffs = seasons => C.tiles({ totals: { w: 1, l: 1, po: [1, 1], ff: 1, finals: 0, titles: 0 }, seasons })
    .find(t => t.label.startsWith('Playoffs')).small;
  assert.equal(playoffs([{ season: 2000, reached: 'ff' }]), '');
  assert.equal(playoffs([{ season: 2000, reached: 'ff' }, { season: 2005, reached: 'ff' }]), 'Final Four included');
});

test('clubs: a best finish reached only in 2000-01 has its words', () => {
  const tiles = seasons => C.tiles({ totals: { w: 1, l: 1, po: [0, 0], ff: 0, finals: 0, titles: 0 }, seasons });
  const best = s => tiles(s).find(t => t.label === 'Best finish').value;
  assert.equal(best([{ season: 2000, finish: 'ts', reached: 'ts' }]), 'Round of 16');
  assert.equal(best([{ season: 2000, finish: 'po', reached: 'po' }]), 'Quarterfinals');
  assert.equal(best([{ season: 2000, finish: 'ts', reached: 'ts' }, { season: 2002, finish: 'ts', reached: 'ts' }]), 'Top 16');
});

test('clubs: every playoff series of Virtus 2000-01 has its own opponent and wins', () => {
  const d = json('clubs/VIR/2000.json');
  assert.deepEqual(C.seriesRows(2000, d.series, d.games).map(r => [r.opp, r.score]),
    [['EST', '2–0'], ['LJU', '2–0'], ['FOR', '3–0'], ['BAS', '3–2']]);
});

test('clubs: earlier titles are before 2000-01, the SuproLeague one has its note', () => {
  const y = (...years) => years.map(year => ({ year, note: null }));
  const supro = { year: 2001, note: 'SuproLeague' };
  assert.equal(C.earlierText(y(1996, 2000), 3), 'Also champions in 1996 and 2000 (before 2000-01)');
  assert.equal(C.earlierText(y(1977, 1981).concat(supro), 3), 'Also champions in 1977 and 1981 (before 2000-01), and in 2001 (SuproLeague)');
  assert.equal(C.earlierText([supro], 0), 'Champions in 2001 (SuproLeague)');
  assert.equal(C.headline({ seasons: 9, gp: 239, titles: 1 }), '9 seasons · 239 games · 1 title since 2000-01');
});

test('clubs: games a club has no coach for are shown as unknown', () => {
  const mad = json('clubs/MAD.json').seasons.find(r => r.season === 2004);
  const list = C.coachList(mad);
  assert.deepEqual(list.map(c => [c.name, c.gp]), [['Bozidar Maljkovic', 1], [null, mad.gp - 1]]);
  assert.equal(list[1].w, mad.w - list[0].w);
  assert.equal(C.mainCoach(list), 'Unknown and 1\u00a0more');
  const aek = json('clubs/AEK.json').seasons.find(r => r.season === 2001);
  assert.equal(C.mainCoach(C.coachList(aek)), 'Dragan Sakota (5 games unknown)');
  const later = json('clubs/ROA.json').seasons.find(r => r.season === 2007);
  assert.equal(C.coachList(later), later.coaches);
});

test('clubs page: the list says where it starts and what 2000-01 counts', async () => {
  const p = await clubs('');
  assert.ok(p.body.includes('The 2000-01 EuroLeague had no Final Four: its two losing semifinalists are counted in that column.'));
  assert.match(p.body, /Numbers count from 1991-92/);
  assert.doesNotMatch(p.body, /2007-08/);
});

test('clubs page: records before 2007-08 are text, the lead says which games open', async () => {
  const vir = await clubs('?team=VIR');
  const rec = vir.body.split('<section ').find(s => s.includes('cl-records-h'));
  assert.doesNotMatch(rec, /replay\.html\?season=200[0-6]&/);
  assert.match(rec, /<span class="game">/);
  assert.match(rec, /since 1991-92\./);
  assert.equal((await clubs('?team=FOR&season=2000')).sub, 'Semifinals');
  const oly = await clubs('?team=OLY');
  assert.match(oly.body, /Totals for this club since 1991-92/);
});

test('clubs page: an old season asks for no rotation or lineup file', async () => {
  for (const q of ['?team=VIR&season=2000', '?team=UKS&season=2004']) {
    const p = await clubs(q);
    assert.deepEqual(p.asked.filter(f => /^(rotations|lineups)\//.test(f)), [], q);
    assert.deepEqual(p.errors, []);
  }
  assert.ok((await clubs('?team=OLY&season=2012')).asked.includes('lineups/2012.json'));
});

test('clubs page: a season the club did not play is a plain not found', async () => {
  const p = await clubs('?team=ULK&season=2004');
  assert.match(p.body, /We don’t have this season[\s\S]*since 1991-92/);
});

const bestOf = (club, name) => {
  const c = json('clubs/' + club + '.json').coaches.find(x => x.name === name);
  return C.finishText(c.finish, c.reached, C.coachFinishSeason(c));
};

test('clubs: a coach whose best finish was reached only in 2000-01 has its words', () => {
  assert.equal(bestOf('AEK', 'Dusan Ivkovic'), 'Semifinals');
  assert.equal(bestOf('FOR', 'Carlo Recalcati'), 'Semifinals');
  assert.equal(bestOf('PER', 'Argyris Pedoulakis'), 'Round of 16');
  assert.equal(bestOf('ZAL', 'Algirdas Brazys'), 'Round of 16');      // coached there again, without reaching it
  assert.equal(bestOf('BAR', 'Aito Garcia Reneses'), 'Top 16');       // reached again in 2001-02
  assert.equal(bestOf('LJU', 'Zmagoslav Sagadin'), 'Quarterfinals');
});

test('clubs page: the Coaches table and an old roster', async () => {
  const card = (await clubs('?team=AEK')).body.split('<section ').find(s => s.includes('cl-coaches-h'));
  const ivkovic = card.split('<tr').find(r => r.includes('Dusan Ivkovic'));
  assert.match(text('<tr' + ivkovic), /Semifinals/);
  assert.doesNotMatch(text('<tr' + ivkovic), /Final Four/);
  const note = /Impact and wins start in 2007-08\./;
  assert.match((await clubs('?team=VIR&season=2000')).body, note);
  assert.doesNotMatch((await clubs('?team=OLY&season=2012')).body, note);
});

/* ---------- Coaches ---------- */

test('coaches: finish words of 2000-01', () => {
  const index = { season: 2026, playing: [] };
  assert.equal(Co.finishTxt({ season: 2000, finish: 'ff' }, index), 'Semifinals');
  assert.equal(Co.finishTxt({ season: 2000, finish: 'ts' }, index), 'Round of 16');
  assert.equal(Co.finishTxt({ season: 2000, finish: 'po' }, index), 'Quarterfinals');
  assert.equal(Co.finishTxt({ season: 2001, finish: 'ff' }, index), 'Final Four');
});

test('coaches: playoffs of 2000-01 alone include no Final Four', () => {
  const p = (...years) => ({ career: { po_w: 1, po_l: 1 }, seasons: years.map(season => ({ season, po_w: 1, po_l: 0 })) });
  assert.equal(Co.playoffsNote(p(2000)), '');
  assert.equal(Co.playoffsNote(p(2000, 2001)), 'Final Four included');
  assert.equal(Co.playoffsNote({ career: { po_w: 0, po_l: 0 }, seasons: [] }), 'no playoff games');
});

test('coaches page: since 2000-01, with the note about its semifinalists', async () => {
  const list = await coaches('');
  const table = list.el('co-list').innerHTML;
  assert.ok(table.includes(NOTE));
  assert.match(table, /since 2000-01 count/);
  const messina = await coaches('?code=WAF');
  assert.match(messina.body, /since 2000-01 count/);
  assert.ok(messina.body.includes('2000-01 had no Final Four'));
  const later = await coaches('?code=003516');
  assert.ok(!later.body.includes('had no Final Four'));
  const none = await coaches('?code=NOPE1');
  assert.match(none.body, /since 2000-01/);
});

/* ---------- Seasons ---------- */

test('seasons: the format line of 2000-01 and 2001-02', () => {
  assert.equal(N.formatLine(json('season_pages/2000.json').format),
    '24 teams, 4 groups, round of 16, best-of-three quarterfinals, best-of-five semifinals and final');
  assert.equal(N.formatLine(json('season_pages/2001.json').format), '32 teams, 4 groups, Top 16, Final Four');
});

test('seasons: a trend without a value is left out', () => {
  assert.deepEqual(N.trendTiles(json('season_pages/2000.json').trend, 2000).map(t => t.key), ['pts', 'fg3_rate']);
});

test('season page 2000-01: its words, its note and its playoffs', async () => {
  const p = await seasons('?season=2000');
  assert.match(text(p.body), /Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the SuproLeague ?\./);
  assert.ok(p.body.includes('href="seasons.html?season=2000s">SuproLeague</a>'));
  assert.match(p.body, /<h3>Round of 16<\/h3>[\s\S]*<h3>Quarterfinals<\/h3>/);
  assert.match(text(p.body), /Semifinals/);
  assert.doesNotMatch(p.body.split('<section ').find(s => s.includes('sn-standings-h')), /Final Four|Top 16/);
  assert.match(p.body, /Points a game and the three-point share: regular season only\.</);
  assert.doesNotMatch(p.body, /Pace page|replay\.html/);
  assert.deepEqual(p.errors, []);
});

test('season page: a forfeit is said, with its clubs and score', async () => {
  const p = await seasons('?season=2003');
  assert.match(text(p.body), /Maccabi Tel Aviv was awarded a forfeit against Valencia Basket , 20–0\. It counts in the official standings, but in no record, rating or streak\./);
  assert.match(p.body, /Points a game and the three-point share: regular season and Top 16 only\.</);
  assert.match((await seasons('?season=2012')).body, /Pace page/);
  assert.match((await seasons('?season=1989')).body, /since 1991-92/);
});

/* ---------- Logos and links ---------- */

test('logos: only a club with an image has one', () => {
  const logos = createTeamLogos({ names: {}, colorOf: () => '#000000', onColorOf: () => '#ffffff' });
  assert.deepEqual(['UKS', 'FOR'].map(logos.has), [false, true]);
});

test('the season replay shows Ulker by its code and asks for no image', async () => {
  const p = await seasons('?season=2001');
  const svg = p.el('rp-svg').innerHTML;
  assert.match(svg, />UKS<\/text>/);
  assert.doesNotMatch(svg, /UKS\.png/);
  assert.match(svg, /VIR\.png/);
});

test('player links: every code with a career page can be linked by code', () => {
  const links = createPlayerLinks(json('current/player_index.json'));
  const codes = fs.readdirSync(path.join(DOCS, 'data/careers')).map(f => f.slice(0, -5));
  assert.deepEqual(codes.filter(code => !links.url('', { code })), []);
});
