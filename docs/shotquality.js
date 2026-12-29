'use strict';

/* Shot Quality page: wiring only. Shaping, sorting and URL state come from ShotQualityCore (shotquality-core.js). */

const SQ_INDEX_URL = 'data/shots/index.json';
const SQ_CLOCK_URL = 'data/shots/clock.json';

const sq = {
  index: null,
  seasons: [],           // newest first
  state: null,           // {tab, season, sort, from}: from = a zone of the Players tab, null = anywhere
  side: 'off',
  phase: 'all',          // steals filter on the Games tab
  more: false,
  cache: {},             // season -> Promise of the file
  zoneCache: {},         // season or 'career' -> Promise of the zone file
  clock: null,           // Promise of clock.json (League tab), null inside when it cannot be loaded
  clockZone: 'all',
  clockSeason: 'all',
  token: 0,              // drops results of superseded loads
};

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);
const Q = ShotQualityCore;

function loadSeason(s) {
  if (!sq.cache[s]) {
    sq.cache[s] = fetchJSON('data/shots/' + s + '.json').catch(e => { delete sq.cache[s]; throw e; });
  }
  return sq.cache[s];
}

// zones/{season}.json or zones/career.json; a failed load is asked for again.
function loadZones(name) {
  if (!sq.zoneCache[name]) {
    sq.zoneCache[name] = fetchJSON('data/shots/zones/' + name + '.json').catch(e => { delete sq.zoneCache[name]; throw e; });
  }
  return sq.zoneCache[name];
}

function pct(v) { return v === null || v === undefined ? '—' : (v * 100).toFixed(0) + '%'; }
// Old clubs missing from TEAM_NAMES get their names from the Game Finder index (loaded in init, optional).
let oldTeamNames = {};
function teamName(code) { return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || oldTeamNames[code] || code; }

// cols: {key, label, left, extra, rk, cell(row, i) -> html}. The sorted column is highlighted.
function table(cols, rows, sort, cls) {
  const head = cols.map(c => {
    const on = sort && c.key === sort.key;
    return '<th' + (c.aria ? ' aria-label="' + c.aria + '"' : '') + ' class="' + (c.left ? 'l' : '') + (c.extra ? ' sq-extra' : '') + '"'
      + (on ? ' aria-sort="' + (sort.asc ? 'ascending' : 'descending') + '"' : '') + '>'
      + (c.key && !sort.fixed ? '<button type="button" data-sort="' + c.key + '">' + c.label + (on ? ' ▼' : '') + '</button>'
        : '<span class="sq-plain">' + c.label + (on && sort.fixed ? (sort.asc ? ' ▲' : ' ▼') : '') + '</span>')
      + '</th>';
  }).join('');
  const body = rows.map((r, i) => '<tr>' + cols.map(c =>
    '<td class="' + [c.left ? 'l' : '', c.extra ? 'sq-extra' : '', c.rk ? 'rk' : '', on(c, sort) ? 'sorted' : ''].join(' ').trim() + '">'
    + c.cell(r, i) + '</td>').join('') + '</tr>').join('');
  return '<div class="scroll-x"><table' + (sort && sort.free ? '' : ' data-sticky-cols="2"') + ' class="sq-table' + (cls ? ' ' + cls : '') + (sq.more ? ' show-more' : '') + '"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
}
function on(c, sort) { return !!(sort && c.key && c.key === sort.key); }

const RANK = { rk: true, label: '#', aria: 'Rank', cell: (r, i) => String(i + 1) };
const MAKING = { key: 'making', label: 'Shot-making', cell: r => Q.fmtSigned(r.making, 2) };
const PAE = { key: 'pae', label: 'Pts above exp.', cell: r => Q.fmtSigned(r.pae, 0) };
const QUALITY = { key: 'quality', label: 'Shot quality', cell: r => Q.fmtFixed(r.quality, 2) };
const FGA = { key: 'fga', label: 'FGA', cell: r => Number(r.fga).toLocaleString('en-US') };

function playerLink(code, name) { return PlayerLinks.link(name, null, { code }); }

// The player cell: up to two club logos, the name, a line under it (HTML) and the Beyond chance chip.
function playerCell(r, teams, under) {
  const logos = teams.filter(Boolean).slice(0, 2).map(t => TeamLogos.html(t, { size: 18 })).join('');
  const chip = r.beyond ? '<span class="sq-chip">Beyond chance</span>' : '';
  return '<span class="sq-who">' + logos + '<span>' + playerLink(r.code, r.name) + under + chip + '</span></span>';
}

// The note under the players table about the luck range, and what the mark does not say.
function luckNote(career) {
  const fade = Q.fadeSentence(sq.index.chance.fade);
  return '<p class="sq-note">Luck ±: taking the same shots, an average shooter\'s shot-making stays within this of zero 95 times in 100. '
    + 'The mark can be for shooting above or below expected. '
    + (fade ? esc(fade) + ' ' : '')
    + 'No mark does not mean it was all luck: ' + (career ? 'even a career' : 'one season') + ' is often too short to tell. '
    + 'The model knows only where a shot was taken: dunks and layups count in a big man\'s favour, hard shots count against others. '
    + '<a href="about.html#beyond-chance">How it works</a>.</p>';
}

function playersView(file, requestedSort) {
  const sortKey = Q.SORTS.includes(requestedSort) ? requestedSort : Q.defaultSort(sq.state.season);
  const rows = Q.playerRows(file, sortKey);
  if (!rows.length) return '<div class="sq-empty">No players meet the minimum attempts for this season yet.</div>';
  const career = sq.state.season === 'career';
  const c = sq.index.constants;
  const z = (sq.index.chance || {}).z;
  const lead = Q.chanceSentence(rows, z, career);
  const who = { key: null, label: 'Player', left: true, cell: r => (career
    ? playerCell(r, [], '<small>' + esc(seasonLabel(r.first)) + ' – ' + esc(seasonLabel(r.last)) + ' · ' + r.seasons + ' seasons</small>')
    : playerCell(r, r.teams && r.teams.length ? r.teams : [r.team], '')) };
  const making = { key: MAKING.key, label: MAKING.label, cell: r => {
    const range = Q.luckRange(r, z);
    return MAKING.cell(r) + (range === null ? '' : '<small class="sq-range">luck ±' + range.toFixed(2) + '</small>');
  } };
  const cols = [RANK, who, making, PAE, QUALITY, FGA];
  if (!career) {
    cols.push({ key: 'three_share', label: '3PT share', extra: true, cell: r => pct(r.three_share) });
    cols.push({ key: 'rim_share', label: 'Rim share', extra: true, cell: r => pct(r.rim_share) });
    cols.push({ key: 'mid_share', label: 'Mid share', extra: true, cell: r => pct(r.mid_share) });
  }
  const thr = career
    ? 'Career: at least ' + c.min_fga_career.toLocaleString('en-US') + ' attempts over ' + c.min_seasons_career + ' or more seasons.'
    : 'Players with at least ' + (sq.state.season === c.current_season ? c.min_fga_current : c.min_fga_season) + ' attempts' + (sq.state.season === c.current_season ? ' (scaled to games played this season)' : '') + '.';
  return (lead ? '<p class="sq-lead">' + esc(lead) + '</p>' : '') + table(cols, rows, { key: sortKey })
    + '<p class="sq-note">Shot-making is points per shot above expected. Points above expected is the season total. ' + thr + '</p>'
    + (lead ? luckNote(career) : '');
}

// The Players tab for one part of the court. file: the season's zone file, or career.json over careers; careers:
// career.json, for the sentence about the next season. Either is null when its request failed.
function zonesView(file, careers) {
  if (!file) return '<div class="sq-empty sq-zone-fail">The list for this part of the court could not be loaded. Choose Anywhere to see all shots.</div>';
  const st = sq.state, career = st.season === 'career';
  const zone = Q.ZONES.find(o => o.key === st.from);
  const sortKey = Q.zoneSort(st.sort, career);
  const rows = (career ? Q.zoneCareerRows : Q.zoneRows)(file, zone.key, sortKey);
  const count = v => v.toLocaleString('en-US');
  const min = count(file.min[zone.key]);
  const current = st.season === sq.index.constants.current_season;
  const [att, made] = (!career && file.league[zone.key]) || [0, 0];
  // The zone and who is listed from it, under the list and under an empty one.
  const about = '<p class="sq-note">' + esc(zone.where + (career ? ' Careers with at least ' + min + ' attempts from there.'
    : (att ? ' The league made ' + (100 * made / att).toFixed(1) + '% of them.' : '')
      + ' Players with at least ' + min + ' attempts from there' + (current ? ' (scaled to games played this season)' : '') + '.')) + '</p>';
  if (!rows.length) return '<div class="sq-empty">No players meet the minimum attempts for this season' + (current ? ' yet' : '') + '.</div>' + about;
  const z = (sq.index.chance || {}).z;
  const top5 = !career && careers && careers.check && careers.check.zones[zone.key].top5;
  const lead = [Q.chanceSentence(rows, z, career), Q.zoneFade(top5)].filter(Boolean).join(' ');
  const who = { key: null, label: 'Player', left: true, cell: r => playerCell(r, r.teams || [],
    career ? '<small><span class="sq-nw">' + esc(seasonLabel(r.first)) + ' –</span> <span class="sq-nw">' + esc(seasonLabel(r.last)) + '</span></small>' : '') };
  const cols = [RANK, who,
    { key: 'made', label: 'Made', cell: r => count(r.made) + ' of ' + count(r.fga) },
    { key: 'fg', label: 'FG%', cell: r => r.fg.toFixed(1) + '%' },
    { key: 'diff', label: 'Against league', cell: r => {
      const range = Q.luckRange(r, z);
      return Q.fmtSigned(r.diff, 1) + (range === null ? '' : '<small class="sq-range">luck ±' + (100 * range).toFixed(1) + '</small>');
    } },
  ];
  const read = 'Against league: his FG% minus the league\'s from the same zone in the same season'
    + (career ? ', weighted by his attempts in each season' : '') + '. '
    + (z ? 'Luck ±: an average shooter with as many attempts lands within this of the league 95 times in 100. '
      + 'The mark can be for shooting above or below the league. No mark does not mean it was all luck. ' : '')
    + 'This says how often he scores from there, not how hard his shots were.'
    + (zone.key === 'close' ? ' Dunks and layups count as close twos, so big men lead that list.' : '');
  return (lead ? '<p class="sq-lead">' + esc(lead) + '</p>' : '') + table(cols, rows, { key: sortKey }, 'sq-zones')
    + about
    + '<p class="sq-note">' + esc(read) + ' <a href="about.html#zone-leaders">How it works</a>.</p>';
}

function teamsView(file) {
  const rows = Q.teamRows(file, sq.side);
  if (!rows.length) return '<div class="sq-empty">No team data for this season.</div>';
  const def = sq.side === 'def';
  const who = { key: null, label: 'Team', left: true, cell: r => '<span class="sq-who">' + TeamLogos.html(r.code, { size: 22 }) + '<b>' + esc(teamName(r.code)) + '</b></span>' };
  const cols = [RANK, who, MAKING, PAE, QUALITY, FGA];
  let lead = '';
  if (def) {
    const best = rows[0];
    const x = Math.abs(best.making);
    lead = '<p class="sq-lead"><b>' + esc(teamName(best.code)) + '</b>: Opponents scored ' + x.toFixed(2) + (best.making < 0 ? ' fewer' : ' more')
      + ' points per shot than their locations predicted.</p>';
  }
  const note = def
    ? 'Defence shows shots allowed. A negative shot-making number is good: opponents scored fewer points per shot than their shot locations predicted. Shot quality is the expected points of the shots a team allowed. Sorted best defence first.'
    : 'Offence shows a team\'s own shots. Shot quality is the expected points of the shots it took; shot-making is what it scored above that.';
  return lead + table(cols, rows, { key: 'making', fixed: true, asc: def }) + '<p class="sq-note">' + note + '</p>';
}

// Inline SVG line chart sized to its container. series: [{label, color, pts: [{s, v}]}], fmt: y tick formatter.
function lineChart(width, series, fmt) {
  const phone = width < 520;
  const H = phone ? 190 : 220, L = 40, R = 10, T = 8, B = 24;
  const all = series.flatMap(s => s.pts);
  if (!all.length) return '';
  let lo = Math.min(...all.map(p => p.v)), hi = Math.max(...all.map(p => p.v));
  const pad = (hi - lo) * 0.12 || 0.01;
  lo -= pad; hi += pad;
  const s0 = Math.min(...all.map(p => p.s)), s1 = Math.max(...all.map(p => p.s));
  const x = s => L + (s1 === s0 ? 0 : (s - s0) / (s1 - s0) * (width - L - R));
  const y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  const step = phone ? 6 : 2;
  let g = '';
  for (let i = 0; i <= 3; i++) {
    const v = lo + (hi - lo) * i / 3;
    g += '<line class="ax" x1="' + L + '" x2="' + (width - R) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '" opacity=".5"/>'
      + '<text class="tx" x="' + (L - 6) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + esc(fmt(v)) + '</text>';
  }
  // Ticks every `step` seasons, then always the newest season (anchored to the end); a tick closer than a step to it is dropped.
  const ticks = Q.tickSeasons(s0, s1, step);
  ticks.forEach(s => {
    const a = s === s0 ? 'start' : (s === s1 ? 'end' : 'middle');
    g += '<text class="tx" x="' + x(s).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="' + a + '">' + esc(seasonLabel(s)) + '</text>';
  });
  const lines = series.map(se => {
    const d = se.pts.map((p, i) => (i ? 'L' : 'M') + x(p.s).toFixed(1) + ' ' + y(p.v).toFixed(1)).join(' ');
    const dots = se.pts.map(p => '<circle cx="' + x(p.s).toFixed(1) + '" cy="' + y(p.v).toFixed(1) + '" r="2.5" fill="' + se.color + '"><title>'
      + esc(se.label + ', ' + seasonLabel(p.s) + ': ' + fmt(p.v)) + '</title></circle>').join('');
    return '<path d="' + d + '" fill="none" stroke="' + se.color + '" stroke-width="2"/>' + dots;
  }).join('');
  const legend = series.length > 1
    ? '<div class="sq-legend">' + series.map(se => '<span><i style="background:' + se.color + '"></i>' + esc(se.label) + '</span>').join('') + '</div>' : '';
  return '<svg viewBox="0 0 ' + width + ' ' + H + '" role="img" aria-label="' + esc(series.map(se => se.label).join(', ')) + ' by season">' + g + lines + '</svg>' + legend;
}

function gameFile(s) {
  return fetchJSON('data/shots/games/' + s + '.json');
}

function standingsTable(file) {
  const rows = Q.standingsRows(file);
  if (!rows.length) return '<div class="sq-empty">No games with shot data for this season yet.</div>';
  const who = { key: null, label: 'Team', left: true, cell: r => '<span class="sq-who">' + TeamLogos.html(r.team, { size: 22 })
    + '<b class="sq-tn-full">' + esc(teamName(r.team)) + '</b><b class="sq-tn-short">' + esc(r.team) + '</b></span>' };
  const cols = [RANK, who,
    { key: null, label: 'GP', aria: 'Games played', cell: r => String(r.gp) },
    { key: null, label: 'W', aria: 'Wins', cell: r => String(r.w) },
    { key: null, label: 'xW', aria: 'Expected wins', cell: r => Q.fmtFixed(r.xw, 1) },
    { key: 'diff', label: 'W − xW', aria: 'Wins minus expected wins', cell: r => Q.fmtSigned(r.diff, 1) },
    { key: null, label: 'Margin', aria: 'Actual margin per game', extra: true, cell: r => Q.fmtSigned(r.margin, 1) },
    { key: null, label: 'xMargin', aria: 'Expected margin per game', extra: true, cell: r => Q.fmtSigned(r.xmargin, 1) },
  ];
  return table(cols, rows, { key: 'diff', fixed: true })
    + '<p class="sq-note">Regular season, including the Top 16 stage in seasons that had one. Expected wins add up each game\'s win probability from its expected-point margin, with a home-court term. Sorted by wins minus expected wins, the teams that won more than their shots suggest first. Margins are per game.</p>';
}

function stealsList(list) {
  const rows = Q.stealRows(list, sq.phase);
  if (!rows.length) return '<div class="sq-empty">No games where the team that lost the shot battle won, for this selection yet.</div>';
  return '<ol class="sq-steals">' + rows.map(r => {
    const x = Math.abs(r.xmargin).toFixed(1);
    return '<li class="sq-steal"><a href="replay.html?season=' + r.season + '&amp;game=' + encodeURIComponent(r.gc) + '">'
      + '<small>' + esc(seasonLabel(r.season)) + ' · ' + esc(Q.phaseLabel(r)) + '</small>'
      + '<b>' + esc(teamName(r.winner)) + ' won despite losing the shot battle by ' + x + '</b>'
      + '<span>' + esc(teamName(r.winner)) + ' ' + r.wp + ', ' + esc(teamName(r.loser)) + ' ' + r.lp
      + ' · expected points ' + Number(r.wx).toFixed(1) + ' to ' + Number(r.lx).toFixed(1) + '</span></a></li>';
  }).join('') + '</ol>';
}

// withStandings: the season view, whose standings table has the W − xW column.
function gamesCaveat(withStandings) {
  return '<p class="sq-caveat-line">Expected points come from how many shots a team took, where it took them, and its free throws. '
    + 'The model does not see turnovers or offensive rebounds, and most of the expected margin comes from taking more shots. '
    + (withStandings ? 'Wins minus expected wins (W − xW) is not just luck: teams that shoot well, or hold opponents to poor shooting, tend to keep doing it, on twos more than on threes. ' : '')
    + '<a href="about.html#shot-quality">How it works</a>.</p>';
}

async function gamesView() {
  const season = sq.state.season;
  if (season === 'all') {
    return gamesCaveat(false) + '<h2 class="sq-h">Biggest steals, all seasons</h2>' + stealsList(sq.index.steals_all || []);
  }
  let file;
  try { file = await gameFile(season); } catch (e) {
    return gamesCaveat(false) + '<div class="sq-empty">No shot-battle data for this season.</div>';
  }
  if (sq.state.season !== season) return null;
  const skipped = file.skipped ? '<p class="sq-note">' + file.skipped + ' game' + (file.skipped === 1 ? '' : 's') + ' without shot data for both teams left out.</p>' : '';
  return gamesCaveat(true) + '<h2 class="sq-h">Expected standings</h2>' + standingsTable(file) + skipped
    + '<h2 class="sq-h">Steals</h2>' + stealsList(file.steals || []);
}

function luckView(file) {
  const rows = Q.luckRows(file);
  if (!rows.length) return '<div class="sq-empty">No games with shot data for this season yet.</div>';
  const c = sq.index.constants, carry = c.making_carry || {};
  const r2 = k => (carry[k] && carry[k].r !== null ? carry[k].r.toFixed(2) : null);
  const kept = Math.round(100 * (c.three_keep === undefined ? 0.5 : c.three_keep));
  const fades = r2('own3') && r2('opp3') && r2('own2')
    ? ' Most of it fades: from the first half of a season to the second, a team\'s own three-point shooting barely carries over (correlation ' + r2('own3')
      + ') and its opponents\' hardly at all (' + r2('opp3') + '), while its two-point shooting lasts better (' + r2('own2') + ').' : '';
  const intro = '<p class="sq-caveat-line">Points gained or lost because a team\'s threes, and its opponents\', went in more or less often than their locations suggest.'
    + fades + ' It is not all luck: good shooting and good defence are in it too. <a href="about.html#three-point-luck">How it works</a>.</p>';
  const hot = rows[0], cold = rows[rows.length - 1];
  const say = (r, verb) => '<b>' + esc(teamName(r.team)) + '</b> ' + verb + ' ' + Math.abs(r.luck).toFixed(1) + ' points a game'
    + (Q.luckReason(r) ? ', mostly because ' + Q.luckReason(r) : '') + '.';
  const lead = '<p class="sq-lead">' + (hot.luck > 0 ? say(hot, 'gained the most:') : '') + ' ' + (cold.luck < 0 ? say(cold, 'lost the most:') : '')
    + (file.three_pct ? ' The league made ' + file.three_pct.toFixed(1) + '%.' : '') + '</p>';
  const max = Math.max(...rows.map(r => Math.abs(r.luck))) || 1;
  const bar = r => {
    const w = (50 * Math.abs(r.luck) / max).toFixed(1);
    return '<span class="sq-luck"><span class="sq-luck-bar" aria-hidden="true"><i class="' + (r.luck < 0 ? 'cold' : 'hot') + '" style="width:' + w + '%"></i></span>'
      + '<span>' + Q.fmtSigned(r.luck, 1) + '</span></span>';
  };
  const who = { key: null, label: 'Team', left: true, cell: r => '<span class="sq-who">' + TeamLogos.html(r.team, { size: 22 })
    + '<b class="sq-tn-full">' + esc(teamName(r.team)) + '</b><b class="sq-tn-short">' + esc(r.team) + '</b></span>' };
  const cols = [RANK, who,
    { key: 'luck', label: '3PT luck', aria: 'Three-point luck, points per game', cell: bar },
    { key: null, label: 'Own', aria: 'From its own threes, points per game', extra: true, cell: r => Q.fmtSigned(r.own, 1) },
    { key: null, label: 'Opp.', aria: 'From opponents\' threes, points per game', extra: true, cell: r => Q.fmtSigned(r.opp, 1) },
    { key: null, label: '3P%', aria: 'Own three-point percentage', extra: true, cell: r => (r.p3 === null ? '—' : r.p3.toFixed(1)) },
    { key: null, label: 'Opp. 3P%', aria: 'Opponents\' three-point percentage', extra: true, cell: r => (r.opp_p3 === null ? '—' : r.opp_p3.toFixed(1)) },
    { key: null, label: 'Margin', aria: 'Actual margin per game and place', cell: r => Q.fmtSigned(r.margin, 1) + '<small>#' + r.rank + '</small>' },
    { key: null, label: 'Adj.', aria: 'Margin with ' + kept + '% of the three-point luck kept, and place', cell: r => Q.fmtSigned(r.adj, 1) + '<small>#' + r.adjRank + '</small>' },
  ];
  return lead + intro + table(cols, rows, { key: 'luck', fixed: true })
    + '<p class="sq-note">Points per game, regular season (including the Top 16 stage in seasons that had one). Own: points from the team\'s threes above what their locations suggest. '
    + 'Opp.: the same for its opponents, turned around, so a plus means they missed more than expected. Adj. is the margin with ' + kept
    + '% of the three-point luck kept, about the share that best predicts later games. #: place by that margin.</p>';
}

function loadClock() {
  if (!sq.clock) sq.clock = fetchJSON(SQ_CLOCK_URL).catch(() => { sq.clock = null; return null; });
  return sq.clock;
}

const CLOCK_SHOTS = { all: 'shots', rim: 'shots at the rim', mid: 'mid-range shots', three: 'threes' };

function clockBody(file) {
  const rows = Q.clockRows(file, sq.clockSeason, sq.clockZone);
  const known = rows.filter(r => r.diff !== null);
  const max = Math.max(1, ...known.map(r => Math.abs(r.diff)));
  const best = known[0], worst = known.filter(r => r.key !== 'other').pop();
  const lead = best && worst && best.diff > 0 && worst.diff < 0
    ? '<p class="sq-lead">' + esc(best.lead) + ', ' + CLOCK_SHOTS[sq.clockZone] + ' go in <b>' + best.diff.toFixed(1) + ' percentage points more often</b> than usual from the same spots. '
      + esc(worst.lead) + ', <b>' + Math.abs(worst.diff).toFixed(1) + ' less often</b>.</p>'
    : '';
  const pc1 = v => v.toFixed(1) + '%';
  const bar = r => {
    if (r.diff === null) return '<small>too few shots</small>';
    const w = (50 * Math.abs(r.diff) / max).toFixed(1);
    return '<span class="sq-luck"><span class="sq-luck-bar" aria-hidden="true"><i class="' + (r.diff >= 0 ? 'hot' : 'cold') + '" style="width:' + w + '%"></i></span>'
      + '<span>' + Q.fmtSigned(r.diff, 1) + '</span></span>';
  };
  const cols = [
    { key: null, label: 'Situation', left: true, cell: r => '<b>' + esc(r.label) + '</b><small>' + (r.when ? esc(r.when) + ' · ' : '')
      + r.share.toFixed(1) + '% of shots</small>' },
    { key: 'diff', label: 'Difference', aria: 'Make rate minus expected, in percentage points', cell: bar },
    { key: null, label: 'Made', aria: 'Share of shots made, and the usual share from the same spots',
      cell: r => (r.diff === null ? '—' : pc1(r.fg) + '<small>usual ' + pc1(r.exp) + '</small>') },
  ];
  return lead + '<div class="sq-clock-table">' + table(cols, rows, { key: 'diff', fixed: true, free: true }) + '</div>';
}

function clockCard(file) {
  const seasons = Object.keys((file && file.seasons) || {}).sort();
  if (!seasons.length) return '';
  const newest = seasons[seasons.length - 1];
  if (sq.clockSeason !== 'all' && !seasons.includes(sq.clockSeason)) sq.clockSeason = 'all';
  const toggle = (name, label, opts, value) => '<div class="sq-toggle" role="group" aria-label="' + label + '">' + opts.map(o =>
    '<button type="button" data-clock-' + name + '="' + o[0] + '" aria-pressed="' + (o[0] === value) + '">' + esc(o[1]) + '</button>').join('') + '</div>';
  return '<section class="sq-chart" id="sq-clock"><h2>What the clock does to a shot</h2>'
    + '<p>How often shots go in compared with the usual make rate from the same spots, by what happened just before.</p>'
    + '<div class="sq-clock-controls">'
    + toggle('zone', 'Shot type', [['all', 'All shots'], ['rim', 'Rim'], ['mid', 'Mid-range'], ['three', 'Threes']], sq.clockZone)
    + toggle('season', 'Seasons', [['all', 'Since ' + seasonLabel(parseInt(seasons[0], 10))], [newest, seasonLabel(parseInt(newest, 10))]], sq.clockSeason)
    + '</div><div id="sq-clock-body">' + clockBody(file) + '</div>'
    + '<p class="sq-note">Each shot counts once. There is no shot clock in the data: "late" is the time since the possession started. A fast break usually '
    + 'meets fewer defenders and a late shot is often forced, so this is about the whole situation, not the clock alone. '
    + '<a href="about.html#shot-clock">How it works</a>.</p></section>';
}

function leagueView(clock) {
  const ix = sq.index;
  const rim = Q.trendSeries(ix, 'rim_share');
  const rimPct = v => (v * 100).toFixed(0) + '%';
  const rimNote = rim.length > 1
    ? ' The rim share runs from ' + rimPct(rim[0].v) + ' in ' + seasonLabel(rim[0].s) + ', with a low of ' + rimPct(Math.min(...rim.map(p => p.v)))
      + ', to ' + rimPct(rim[rim.length - 1].v) + ' in ' + seasonLabel(rim[rim.length - 1].s) + ', and much of that points to a change in how the data was recorded.'
    : '';
  const w = Math.max(240, ($('sq-content').clientWidth || 340) - 26);
  const cp = 'var(--accent-blue)', cx = 'var(--accent-gold)', cg = 'var(--accent-green)', co = 'var(--accent-orange)', cpu = 'var(--accent-purple)';
  const dec = v => v.toFixed(2);
  const pc = v => (v * 100).toFixed(0) + '%';
  const card = (title, blurb, body, extra) =>
    '<section class="sq-chart"><h2>' + title + '</h2><p>' + blurb + '</p>' + body + (extra || '') + '</section>';
  return clockCard(clock) + card('Points per shot and expected points per shot',
      'Expected points follow where shots are taken; points follow what went in. Each season\'s expectation comes from that season\'s own make rates, so the two lines stay close by design.',
      lineChart(w, [
        { label: 'Points per shot', color: cp, pts: Q.trendSeries(ix, 'pts_per_shot') },
        { label: 'Expected points per shot', color: cx, pts: Q.trendSeries(ix, 'xpts_per_shot') },
      ], dec))
    + card('Three-point share of shots', 'The share of field-goal attempts that were threes, every game counted, playoffs too.',
      lineChart(w, [{ label: 'Three-point share', color: cg, pts: Q.trendSeries(ix, 'three_share') }], pc))
    + card('Rim and mid-range share of shots', 'Rim: twos within 1.5 m of the basket. Mid-range: all other twos.',
      lineChart(w, [
        { label: 'Rim share', color: co, pts: Q.trendSeries(ix, 'rim_share') },
        { label: 'Mid-range share', color: cpu, pts: Q.trendSeries(ix, 'mid_share') },
      ], pc),
      '<p class="sq-caveat">Older seasons recorded shot locations differently, so rim and mid-range shares are not comparable across eras.' + rimNote + '</p>');
}

function syncControls() {
  const st = sq.state;
  Q.TABS.forEach(t => {
    const b = $('sq-tab-' + t);
    b.setAttribute('aria-selected', String(st.tab === t));
    b.tabIndex = st.tab === t ? 0 : -1;
  });
  $('sq-season-field').hidden = st.tab === 'league';
  // Career has no team view, so its option only shows on Players; All seasons (steals only) only on Games.
  const career = $('sq-season').querySelector('option[value="career"]');
  if (career) career.hidden = career.disabled = st.tab !== 'players';
  const all = $('sq-season').querySelector('option[value="all"]');
  if (all) all.hidden = all.disabled = st.tab !== 'games';
  $('sq-phase-field').hidden = st.tab !== 'games';
  $('sq-phase').value = sq.phase;
  $('sq-season').value = String(st.season);
  $('sq-side-field').hidden = st.tab !== 'teams';
  $('sq-from-field').hidden = st.tab !== 'players';
  $('sq-from').value = st.from || '';
  $('sq-more-field').hidden = !(st.tab === 'players' && st.season !== 'career' && !st.from) && !(st.tab === 'games' && st.season !== 'all') && st.tab !== 'luck';
  $('sq-more').setAttribute('aria-pressed', String(sq.more));
  document.querySelectorAll('#sq-side-field button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.side === sq.side)));
  const q = new URLSearchParams({ tab: st.tab });
  if (st.tab !== 'league') q.set('season', st.season);
  if (st.tab === 'players' && st.sort) q.set('sort', st.sort);
  if (st.tab === 'players' && st.from) q.set('from', st.from);
  history.replaceState(null, '', location.pathname + '?' + q.toString());
}

async function render() {
  const st = sq.state;
  if (st.tab !== 'players' && st.season === 'career') st.season = sq.seasons[0];
  if (st.tab !== 'games' && st.season === 'all') st.season = sq.seasons[0];
  const my = ++sq.token;
  syncControls();
  const box = $('sq-content');
  try {
    if (st.tab === 'league') {
      const clock = await loadClock();
      if (my === sq.token) box.innerHTML = leagueView(clock);
      return;
    }
    if (st.tab === 'games') {
      const html = await gamesView();
      if (my === sq.token && html !== null) box.innerHTML = html;
      return;
    }
    if (st.tab === 'luck') {
      const file = await gameFile(st.season);
      if (my === sq.token) box.innerHTML = luckView(file);
      return;
    }
    if (st.tab === 'players' && st.from) {
      const orNull = name => loadZones(name).catch(() => null);
      const careers = orNull('career');
      const [file, check] = await Promise.all([st.season === 'career' ? careers : orNull(st.season), careers]);
      if (my === sq.token) box.innerHTML = zonesView(file, check);
      return;
    }
    if (st.tab === 'players' && st.season === 'career') {
      box.innerHTML = playersView(Q.careerFile(sq.index), st.sort);
      return;
    }
    const file = await loadSeason(st.season);
    if (my !== sq.token) return;
    box.innerHTML = st.tab === 'players' ? playersView(file, st.sort) : teamsView(file);
  } catch (e) {
    if (my !== sq.token) return;
    box.innerHTML = ErrorState.loadFailed();
  }
}

// Redraws only the card's numbers, so the pressed button keeps the focus.
async function setClock(button) {
  if (button.dataset.clockZone) sq.clockZone = button.dataset.clockZone;
  else sq.clockSeason = button.dataset.clockSeason;
  button.parentElement.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  const file = await loadClock();
  if (file && $('sq-clock-body')) $('sq-clock-body').innerHTML = clockBody(file);
}

function update(patch) {
  sq.state = Object.assign({}, sq.state, patch);
  render();
}

function bind() {
  document.querySelectorAll('.sq-tab').forEach(b => b.addEventListener('click', () => update({ tab: b.dataset.tab })));
  $('sq-tab-players').parentElement.addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    const i = Q.TABS.indexOf(sq.state.tab) + (e.key === 'ArrowRight' ? 1 : -1);
    const t = Q.TABS[(i + Q.TABS.length) % Q.TABS.length];
    update({ tab: t });
    $('sq-tab-' + t).focus();
  });
  $('sq-season').addEventListener('change', e => {
    const v = e.target.value;
    update({ season: v === 'career' || v === 'all' ? v : parseInt(v, 10) });
  });
  $('sq-from').addEventListener('change', e => {
    const from = e.target.value || null;
    // The sort keys of a zone list are not those of the Anywhere list.
    update({ from, sort: !!from === !!sq.state.from ? sq.state.sort : null });
  });
  document.querySelectorAll('#sq-side-field button').forEach(b => b.addEventListener('click', () => { sq.side = b.dataset.side; render(); }));
  $('sq-phase').addEventListener('change', e => { sq.phase = e.target.value; render(); });
  $('sq-more').addEventListener('click', () => { sq.more = !sq.more; render(); });
  $('sq-content').addEventListener('click', e => {
    const b = e.target.closest('button[data-sort]');
    if (b) update({ sort: b.dataset.sort });
    const c = e.target.closest('button[data-clock-zone], button[data-clock-season]');
    if (c) setClock(c);
  });
  let t = null, lastW = window.innerWidth;
  window.addEventListener('resize', () => {
    clearTimeout(t);
    t = setTimeout(() => { if (window.innerWidth !== lastW && sq.state.tab === 'league') render(); lastW = window.innerWidth; }, 150);
  });
}

// Early in a season nobody has reached the attempts threshold yet: open the newest season that has qualifiers.
async function newestWithQualifiers(start) {
  const order = sq.seasons.filter(s => s <= start);
  for (const s of order) {
    try {
      if ((await loadSeason(s)).players.some(r => r.q === true)) return s;
    } catch (e) { return start; }
  }
  return start;
}

async function init() {
  try {
    sq.index = await fetchJSON(SQ_INDEX_URL);
  } catch (e) {
    $('sq-content').innerHTML = ErrorState.loadFailed();
    return;
  }
  sq.seasons = (sq.index.seasons || []).slice().sort((a, b) => b - a);
  $('sq-season').innerHTML = sq.seasons.map(s => '<option value="' + s + '">' + esc(seasonLabel(s)) + '</option>').join('')
    + '<option value="career">Career</option><option value="all">All seasons</option>';
  const p = Q.parseParams(location.search);
  const cur = sq.index.constants.current_season;
  let season = p.season === 'career' || p.season === 'all' || sq.seasons.includes(p.season) ? p.season : (sq.seasons.includes(cur) ? cur : sq.seasons[0]);
  if (p.season === null) season = await newestWithQualifiers(season);
  try { oldTeamNames = (await fetchJSON('data/finder/index.json')).names || {}; } catch (e) { /* codes stay as is */ }
  sq.state = { tab: p.tab, season, sort: p.sort, from: p.from };
  bind();
  await PlayerLinks.ready;
  render();
}

init();
