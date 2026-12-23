/* Table HTML for the Game Finder: games, grouped, streaks and the games of one streak. No DOM, no fetch.
   `h` supplies what the page knows: esc(text), playerLink(code), playerName(code) (markup), playerText(code),
   teamLogo(code), teamText(code) and teamLink(code, season, html).
   Defines one browser global, FinderTables; also exported for Node. */

(function () {
  'use strict';

  const FC = typeof module !== 'undefined' && module.exports ? require('./finder-core.js') : window.FinderCore;

  const PLAYER_STATS = ['pts', 'reb', 'ast', 'stl', 'blk', 'fg3m', 'pir', 'pm'];
  const TEAM_STATS = ['mar', 'pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fg3m', 'pir'];
  // Team stats added up from the players, which leaves out what is credited to no player.
  const SUMMED = ['reb', 'oreb', 'dreb', 'tov', 'pir'];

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

  const dateLink = (r, h) => '<a href="replay.html?season=' + r.season + '&game=' + encodeURIComponent(r.gc) + '">' +
    h.esc(FC.formatDate(r.date)) + '</a>';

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
      { key: 'st', label: 'GS', sortable: true, html: r => (r.st ? '\u2713' : '') },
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
      h.esc(stat === 'min' ? fmtMin(g.best * 60) : fmtValue(stat, g.best)) + '</td></tr>').join('');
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
        '<span class="st-narrow st-dates"><span>' + from + ' \u2013</span> <span>' + to + '</span>' + (run.active ? ' ' + badge : '') + '</span></td>' +
        '<td class="l st-wide">' + from + '</td><td class="l st-wide">' + to + '</td>' +
        '<td class="l st-wide">' + (run.active ? badge : '') + '</td>' +
        '<td><button type="button" class="streak-toggle" data-run="' + i + '" aria-expanded="' + isOpen +
        '" aria-label="' + h.esc('Games: ' + label + ', ' + run.len + ' in a row from ' + FC.formatDate(run.from)) +
        '">Games</button></td></tr>' + (isOpen ? streakGamesRow(run, i, s, h) : '');
    }).join('');
    return card(head, body, runs.length, shown, 'class="finder-table streak-table"');
  }

  // The note under a team result that rests on a summed stat; '' for any other.
  function teamNote(s) {
    if (s.who !== 'team') return '';
    const summed = keys => keys.some(k => SUMMED.indexOf(k) >= 0);
    const shows = s.mode === 'streaks' ? summed(s.conds.map(c => c.stat))
      : s.view === 'games' || summed([groupStat(s)]);
    return shows ? '<p class="result-note">Team rebounds, turnovers and PIR add up the players. ' +
      'Official team totals also count a few credited to no player.</p>' : '';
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

  // Beside the number of streaks, above the table: what does not end one (plain text).
  function streakRules(s) {
    const rules = [];
    if (s.who !== 'team') rules.push('A game the player missed does not end a streak.');
    if (!s.one && s.from !== s.to) rules.push('Streaks carry over between seasons.');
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

  const api = { gamesTable, groupsTable, streaksTable, streakGamesRow, teamNote, annulledNote, streakRules, streakNote,
    noStreaksText, count };
  if (typeof window !== 'undefined') window.FinderTables = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
