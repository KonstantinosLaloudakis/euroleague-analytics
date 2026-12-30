/* Table HTML for the Game Finder: games, grouped, streaks and the games of one streak. No DOM, no fetch.
   `h` supplies what the page knows: esc(text), playerLink(code), playerName(code) (markup), playerText(code),
   teamLogo(code), teamText(code), teamLink(code, season, html), hasReplay(season), unknownStarter (markup),
   firstPbp and seasonLabel(season).
   Defines one browser global, FinderTables; also exported for Node. */

(function () {
  'use strict';

  const FC = typeof module !== 'undefined' && module.exports ? require('./finder-core.js') : window.FinderCore;
  // In the browser the constants are no properties of `window`: they are named here, constants.js having run.
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js')
    : { SUPRO, SUPRO_MARK, SUPRO_KEY, SIENA_NOTE, isSupro, isFiba, gameTotalsNote, FIBA_MARK, FIRST_BOX_SEASON };

  const PLAYER_STATS = ['pts', 'reb', 'ast', 'stl', 'blk', 'fg3m', 'pir', 'pm'];
  const TEAM_STATS = ['mar', 'pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fg3m', 'pir'];

  function fmtMin(sec) {
    if (sec == null) return '\u2014';
    const total = Math.round(sec);
    const s = total % 60;
    return Math.floor(total / 60) + ':' + (s < 10 ? '0' : '') + s;
  }
  // A count with a thousands separator.
  const count = n => Number(n).toLocaleString('en-US');
  const signed = v => (v > 0 ? '+' + v : String(v));
  function fmtValue(key, v) {
    if (v == null) return '\u2014';
    return key === 'mar' ? signed(v) : String(v);
  }
  const statText = (key, row, h) => h.esc(key === 'min' ? fmtMin(row.sec) : fmtValue(key, row[key]));

  const teamCell = (code, h) =>
    '<span class="team-cell">' + h.teamLogo(code) + '<span>' + h.esc(code) + '</span></span>';

  // A SuproLeague game is marked (`K.SUPRO_MARK`, explained under the table), a game of FIBA's seasons by its name.
  const fromSupro = r => K.isSupro(r.season, r.gc);
  const originMark = r => (fromSupro(r) ? K.SUPRO_MARK : K.isFiba(r.season) ? K.FIBA_MARK : '');

  // Replay needs play-by-play, which the early seasons lack.
  function dateLink(r, h) {
    const date = h.esc(FC.formatDate(r.date));
    const out = h.hasReplay(r.season) ? '<a href="replay.html?season=' + r.season + '&game=' + encodeURIComponent(r.gc) + '">' +
      date + '</a>' : date;
    return originMark(r) ? out + ' ' + originMark(r) : out;
  }

  // The opponent with "@" for an away game; nobody is away at a Final Four.
  function oppCell(r, h) {
    return '<span class="opp-cell">' + (r.home || FC.isNeutral(r) ? '' : '<span>@</span>') +
      h.teamLogo(r.opp) + '<span>' + h.esc(r.opp) + '</span></span>';
  }

  function result(r, h) {
    const ot = r.ot ? ' <span class="res-ot">' + (r.ot > 1 ? r.ot : '') + 'OT</span>' : '';
    return '<span class="' + (r.won ? 'res-w' : 'res-l') + '">' + (r.won ? 'W' : 'L') + ' ' +
      h.esc(r.tp) + '-' + h.esc(r.op) + '</span>' + ot;
  }

  function statColumn(key, s, h) {
    return { key, label: FC.statsFor(s.who)[key].label, sortable: true, strong: key === 'pts',
      html: r => statText(key, r, h) };
  }

  function gameColumns(s, h) {
    const team = s.who === 'team';
    const base = team ? TEAM_STATS : PLAYER_STATS;
    const extra = [];
    s.conds.forEach(c => {
      if (base.indexOf(c.stat) < 0 && c.stat !== 'min' && extra.indexOf(c.stat) < 0) extra.push(c.stat);
    });

    const date = { key: 'date', label: 'Date', left: true, sortable: true, html: r => dateLink(r, h) };
    const who = team
      ? [
        { key: 'team', label: 'Team', left: true, sortable: true,
          html: r => h.teamLink(r.team, r.season, teamCell(r.team, h)) },
        { key: 'opp', label: 'Opp', left: true, sortable: true,
          html: r => h.teamLink(r.opp, r.season, oppCell(r, h)) },
      ]
      : [
        { key: 'p', label: 'Player', left: true, sortable: false, html: r => h.playerLink(r.p) },
        { key: 'team', label: 'Team', left: true, sortable: true, html: r => teamCell(r.team, h) },
        { key: 'opp', label: 'Opp', left: true, sortable: true, html: r => oppCell(r, h) },
      ];
    const res = { key: 'won', label: 'Result', left: true, sortable: true, html: r => result(r, h) };
    const playing = team ? [] : [
      { key: 'st', label: 'GS', sortable: true, html: r => (r.st == null ? h.unknownStarter : r.st ? '\u2713' : '') },
      { key: 'min', label: 'MIN', sortable: true, html: r => fmtMin(r.sec) },
    ];
    return [date].concat(who, res, playing, base.concat(extra).map(k => statColumn(k, s, h)));
  }

  const td = (c, html) => '<td class="' + (c.left ? 'l' : '') + (c.strong ? ' key' : '') + '">' + html + '</td>';

  function card(head, body, total, shown, attrs) {
    const n = Math.min(total, shown);
    return '<div class="finder-card"><div class="table-scroll scroll-x"><table ' + attrs + '><thead><tr>' + head +
      '</tr></thead><tbody>' + body + '</tbody></table></div>' +
      (total > n ? '<div class="more-wrap"><button type="button" class="btn-more" id="f-more">Show more (' +
        count(n) + ' of ' + count(total) + ')</button></div>' : '') + '</div>';
  }

  // `rows` come sorted by `sort`.
  function gamesTable(rows, s, sort, shown, h) {
    const cols = gameColumns(s, h);
    const head = cols.map(c => {
      const on = sort.key === c.key;
      const arrow = on ? (sort.dir === 'asc' ? ' \u25B2' : ' \u25BC') : '';
      return '<th class="' + (c.left ? 'l ' : '') + (c.sortable ? 'sortable ' : '') + (on ? 'sorted' : '') + '"' +
        (c.sortable ? ' data-sort="' + c.key + '" tabindex="0" aria-sort="' +
          (on ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none') + '"' : '') +
        '>' + h.esc(c.label) + arrow + '</th>';
    }).join('');
    const body = rows.slice(0, shown).map(r =>
      '<tr>' + cols.map(c => td(c, c.html(r))).join('') + '</tr>').join('');
    return card(head, body, rows.length, shown, 'class="finder-table" data-sticky-cols="2"');
  }

  const groupStat = s => (s.conds.length ? s.conds[0].stat : 'pts');

  function groupsTable(groups, s, shown, h) {
    const team = s.who === 'team';
    const stat = groupStat(s);
    const head = [team ? 'Team' : 'Player', 'Games', 'First', 'Last', 'Best ' + FC.statsFor(s.who)[stat].label]
      .map((t, i) => '<th class="' + (i === 0 ? 'l' : '') + '">' + h.esc(t) + '</th>').join('');
    const body = groups.slice(0, shown).map(g =>
      '<tr><td class="l"><button type="button" class="pick" data-pick="' + h.esc(g.p) + '">' +
      (team ? '<span class="team-cell">' + h.teamLogo(g.p) + '<span>' + h.esc(h.teamText(g.p)) + '</span></span>'
        : h.playerName(g.p)) + '</button></td>' +
      '<td class="key">' + g.games + '</td><td>' + h.esc(FC.formatDate(g.first)) + '</td><td>' +
      h.esc(FC.formatDate(g.last)) + '</td><td>' +
      h.esc(stat === 'min' ? fmtMin(g.best == null ? null : g.best * 60) : fmtValue(stat, g.best)) + '</td></tr>').join('');
    return card(head, body, groups.length, shown, 'class="finder-table" data-sticky-cols="1"');
  }

  // The stats a run is shown with: those it had to keep.
  function streakStats(s) {
    const keys = s.conds.map(c => c.stat);
    if (s.dd || s.td) keys.push('pts', 'reb', 'ast');
    return keys.length ? Array.from(new Set(keys)) : ['pts'];
  }

  function streakGamesRow(run, i, s, h) {
    const stats = streakStats(s);
    const head = ['Date', 'Opp', 'Result'].map(t => '<th class="l">' + t + '</th>').join('') +
      stats.map(k => '<th>' + h.esc(FC.statsFor(s.who)[k].label) + '</th>').join('');
    const body = run.games.map(r => '<tr><td class="l">' + dateLink(r, h) + '</td><td class="l">' + oppCell(r, h) +
      '</td><td class="l">' + result(r, h) + '</td>' +
      stats.map(k => '<td>' + statText(k, r, h) + '</td>').join('') + '</tr>').join('');
    return '<tr class="streak-games"><td colspan="6" data-run="' + i + '"><div class="streak-scroll scroll-x">' +
      '<table class="streak-list"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>' +
      runNote(run, s, h) + '</td></tr>';
  }

  // Under the opened games of a team's run that reaches into a season with annulled games: a game may be missing there.
  function runNote(run, s, h) {
    const seasons = run.games.map(g => g.season);
    return annulledNote({ who: s.who, from: seasons[0], to: seasons[seasons.length - 1] }, h.annulled, h);
  }

  // Each club of the run, linked to the last season the run played for it.
  function clubs(run, h) {
    return run.teams.map(code => {
      const last = run.games.filter(g => g.team === code).pop();
      return h.teamLink(code, last && last.season, teamCell(code, h));
    }).join(' ');
  }

  // `open` holds the positions of the runs whose games are showing.
  function streaksTable(runs, s, shown, open, h) {
    const team = s.who === 'team';
    const head = '<th>Games</th><th class="l">' + (team ? 'Team' : 'Player') + '</th>' +
      '<th class="l st-wide">From</th><th class="l st-wide">To</th><th class="l st-wide">Active</th>' +
      '<th aria-label="Show games"></th>';
    const badge = '<span class="st-badge">Active</span>';
    const body = runs.slice(0, shown).map((run, i) => {
      const from = h.esc(FC.formatDate(run.from));
      const to = h.esc(FC.formatDate(run.to));
      const label = (team ? h.teamText(run.p) : h.playerText(run.p));
      const who = team
        ? h.teamLink(run.p, run.games[run.games.length - 1].season,
          '<span class="team-cell">' + h.teamLogo(run.p) + '<span>' + h.esc(label) + '</span></span>')
        : h.playerLink(run.p) + '<span class="st-clubs">' + clubs(run, h) + '</span>';
      const isOpen = open.has(i);
      return '<tr><td class="key st-len">' + run.len + '</td><td class="l st-who">' + who +
        Array.from(new Set(run.games.map(originMark).filter(Boolean)), mark => ' ' + mark).join('') +
        '<span class="st-narrow st-dates"><span>' + from + ' \u2013</span> <span>' + to + '</span>' + (run.active ? ' ' + badge : '') + '</span></td>' +
        '<td class="l st-wide">' + from + '</td><td class="l st-wide">' + to + '</td>' +
        '<td class="l st-wide">' + (run.active ? badge : '') + '</td>' +
        '<td><button type="button" class="streak-toggle" data-run="' + i + '" aria-expanded="' + isOpen +
        '" aria-label="' + h.esc('Games: ' + label + ', ' + run.len + ' in a row from ' + FC.formatDate(run.from)) +
        '">Games</button></td></tr>' + (isOpen ? streakGamesRow(run, i, s, h) : '');
    }).join('');
    return card(head, body, runs.length, shown, 'class="finder-table streak-table"');
  }

  const resultNote = html => '<p class="result-note">' + html + '</p>';

  function joinNames(names) {
    return names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] : names.join('');
  }

  // Under a team result whose seasons hold annulled games. `annulled` is the index's {season: [club codes]};
  // `h` needs esc, seasonLabel and teamText.
  function annulledNote(s, annulled, h) {
    if (s.who !== 'team') return '';
    return Object.keys(annulled || {}).map(Number).filter(y => y >= s.from && y <= s.to).map(y => {
      const clubNames = annulled[y].map(h.teamText).sort((a, b) => a.localeCompare(b));
      return resultNote(h.esc('The ' + h.seasonLabel(y) + ' games of ' + joinNames(clubNames) +
        ' were annulled by the league and are left out.'));
    }).join('');
  }

  // Under a search on plus-minus that reaches back to seasons without it. `h` needs firstPbp, seasonLabel and esc.
  function pmNote(s, h) {
    const asked = s.conds.some(c => c.stat === 'pm') || !!(s.sort && s.sort.key === 'pm');
    return asked && s.from < h.firstPbp
      ? resultNote(h.esc('Plus-minus covers games since ' + h.seasonLabel(h.firstPbp) + '.')) : '';
  }

  // Can the search hold games of the SuproLeague, or of FIBA's seasons?
  const reachesSupro = s => s.comp !== 'E' && s.from <= K.SUPRO.season && s.to >= K.SUPRO.season;
  const reachesFiba = s => s.comp !== 'S' && s.from < K.FIRST_BOX_SEASON;

  // Under a search for something no SuproLeague or FIBA game has, while it could hold such games.
  function leftOutNote(s, h) {
    const supro = FC.asksWhatSuproLacks(s) && reachesSupro(s)
      ? resultNote(h.esc('SuproLeague games have no PIR, plus-minus or starters, so this search leaves them out.')) : '';
    const fiba = FC.asksWhatFibaLacks(s) && reachesFiba(s)
      ? resultNote(h.esc('Games before ' + h.seasonLabel(K.FIRST_BOX_SEASON) +
        ' have no PIR, plus-minus, starters or blocks, so this search leaves them out.')) : '';
    return supro + fiba;
  }

  // Under a team search on rebounds or turnovers that can hold SuproLeague or FIBA games: those team lines add up the
  // players, without what the box score credits to the team.
  const GAP_STATS = ['reb', 'oreb', 'dreb', 'tov'];
  const GAP_PHASES = ['RS', 'PO', 'FF'];
  function teamGapNote(s, h) {
    const asked = s.conds.some(c => GAP_STATS.indexOf(c.stat) >= 0) || !!(s.sort && GAP_STATS.indexOf(s.sort.key) >= 0);
    if (s.who !== 'team' || !asked || (s.phases.length && !s.phases.some(p => GAP_PHASES.indexOf(p) >= 0))) return '';
    const supro = reachesSupro(s) && !FC.asksWhatSuproLacks(s);
    const fiba = reachesFiba(s) && !FC.asksWhatFibaLacks(s);
    if (!supro && !fiba) return '';
    const before = 'before ' + h.seasonLabel(K.FIRST_BOX_SEASON);
    const whose = supro && fiba ? 'Team rebounds and turnovers of the SuproLeague and of games ' + before
      : supro ? 'SuproLeague team rebounds and turnovers' : 'Team rebounds and turnovers ' + before;
    return resultNote(h.esc(whose + " add up the players' figures, so they are slightly low."));
  }

  // Under a team search that reaches clubs whose box figures are left out, a player's log missing. `incomplete` is the
  // index's {season: [club codes]}; `h` needs esc, seasonLabel and teamText.
  function incompleteNote(s, incomplete, h) {
    if (s.who !== 'team' || s.comp === 'S') return '';
    // a club named in the search narrows the list; the opponent is never the club a result is about
    const asked = code => (!s.team || code === s.team) && code !== s.opp;
    const clubNames = Object.keys(incomplete || {}).map(Number).filter(y => y >= s.from && y <= s.to).sort()
      .flatMap(y => incomplete[y].filter(asked).map(code => h.teamText(code) + ' (' + h.seasonLabel(y) + ')'));
    return clubNames.length ? resultNote(h.esc('Some player logs are missing, so team figures are left out for ' +
      joinNames(clubNames) + '.')) : '';
  }

  // Under "SuproLeague only" for seasons that have none.
  function noSuproNote(s, h) {
    const year = K.SUPRO.season;
    return s.comp === 'S' && (s.from > year || s.to < year)
      ? resultNote(h.esc('SuproLeague games are from ' + h.seasonLabel(year) + ' only.')) : '';
  }

  // Under a result with games among `rows` that are not the league's. totals: its figures add games up; marked: it
  // shows the marks, of which the SuproLeague's needs its key.
  function sourceNote(rows, totals, marked = true) {
    const text = [totals ? K.gameTotalsNote(rows) : '', marked && rows.some(fromSupro) ? K.SUPRO_KEY : ''].filter(Boolean);
    return text.length ? resultNote(text.join(' ')) : '';
  }

  // Under a team result with a SuproLeague game of Siena: why its box figures are dashes.
  function sienaNote(rows, s, h) {
    return s.who === 'team' && rows.some(r => r.team === 'SIE' && fromSupro(r))
      ? resultNote(h.esc(K.SIENA_NOTE)) : '';
  }

  // Beside the number of streaks, above the table: what does not end one (plain text).
  // `rows` are all rows of the loaded seasons.
  function streakRules(s, rows = []) {
    const rules = [];
    if (s.who !== 'team') rules.push('A game the player missed does not end a streak.');
    if (!s.one && s.from !== s.to) rules.push('Streaks carry over between seasons.');
    // Where the search's own line says that whole seasons are left out, that is not said twice.
    if (rows.some(r => r.season >= s.from && r.season <= s.to && !FC.neverHas(r, s) && FC.lacksFigure(r, s))) {
      rules.push('A game without a searched figure is skipped unless it fails the search anyway.');
    }
    return rules.join(' ');
  }

  // Under a streaks table. `first` names the first season there is.
  function streakNote(first, h) {
    return resultNote('Streaks are counted inside the chosen seasons; the data starts in ' + h.esc(first) + '.');
  }

  // What to say when a search finds no streak (plain text).
  function noStreaksText(s, latestSeason, h) {
    let text = 'No streaks of 2 or more games.';
    if (s.active) {
      text += s.to < latestSeason ? ' Active streaks need the seasons up to ' + h.seasonLabel(latestSeason) + '.'
        : ' Turn off "Active only" to see streaks that have ended.';
    }
    return text;
  }

  const api = { gamesTable, groupsTable, streaksTable, streakGamesRow, annulledNote, pmNote, streakRules, streakNote,
    noStreaksText, count, leftOutNote, noSuproNote, sourceNote, teamGapNote, sienaNote,
    incompleteNote };
  if (typeof window !== 'undefined') window.FinderTables = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
