/* A player's and a club's moves for the Careers, Clubs, Projections and Seasons pages, from data/transfers/ (build_transfers.py).
   Needs TransfersCore, whose wording it uses; the club card also needs PlayerNames and PlayerLinks. Works like honours.js: one
   browser global, Moves. Pages draw first and fill their moves in afterwards; without the files, or with broken ones, there are
   none. A file is only asked for when a page needs it: players.json is large and serves one player's page. In Node only
   createMoves is exported. */

(function () {
  'use strict';

  const T = typeof window !== 'undefined' ? window.TransfersCore : require('./transfers-core.js');

  const DIR = 'data/transfers/';
  const SHOWN = 6;   // lines of a career before the rest is folded away

  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  /* ── The files ──────────────────────────────────────────────── */

  const isRow = r => Array.isArray(r) && Number.isInteger(r[0]) && r[0] >= T.FIRST && (r[1] === 'in' || r[1] === 'out') && typeof r[2] === 'string';
  const isEntry = e => ['in', 'out', 'there'].every(k => Array.isArray(e[k]) && e[k].every(r => r && typeof r.n === 'string'));
  const isIndex = i => !!i && Array.isArray(i.seasons);

  /* load(url) -> Promise of the file's data, rejecting when it cannot be had. */
  function createMoves(load, core) {
    const C = core || T;
    let players = {}, index = null, playersAsked = null, indexAsked = null;
    const seasons = new Map();

    const askPlayers = () => playersAsked || (playersAsked = load(DIR + 'players.json')
      .then(data => { if (data && typeof data === 'object') players = data; })
      .catch(() => {}));
    const askIndex = () => indexAsked || (indexAsked = load(DIR + 'index.json')
      .then(data => { if (isIndex(data)) index = data; })
      .catch(() => {}));
    const askSeason = season => {
      if (!seasons.has(season)) seasons.set(season, load(DIR + season + '.json').catch(() => null));
      return seasons.get(season);
    };

    /* A player's rows of players.json from the first season with moves, oldest first; [] before `ready`. */
    function player(code) {
      const rows = Object.prototype.hasOwnProperty.call(players, code) ? players[code] : null;
      return Array.isArray(rows) ? rows.filter(isRow) : [];
    }

    /* The club's entry of a season's file, or null: no such file, a season before the first, a club that was not in it.
       Never rejects. */
    async function clubSeason(code, season) {
      if (!(season >= T.FIRST)) return null;
      const [data] = await Promise.all([askSeason(season), askIndex()]);
      const entry = data && Array.isArray(data.clubs) ? data.clubs.find(c => c && c.c === code) : null;
      return entry && isEntry(entry) ? entry : null;
    }

    /* Whether the Transfers page has that season; with no season, whether it has any. */
    async function has(season) {
      await askIndex();
      return !!index && (season === undefined ? index.seasons.length > 0 : season >= T.FIRST && index.seasons.includes(season));
    }

    /* ── Careers ── */

    const via = v => (Array.isArray(v) ? v : null);
    const toRow = r => ({ k: r[3], t: r[4], tn: r[5], ts: r[8] || null, via: via(r[7]) });
    const fromRow = r => ({ k: r[3], f: r[4], fn: r[5], via: via(r[7]) });
    const club = code => C.clubName(code, null);
    const during = (...rows) => (rows.some(r => r[6] === 'during') ? ' (during the season)' : '');

    /* TransfersCore's words, with the side that is not known said. `row` = as toRow, `from` = the code of the club left. */
    const nextText = (row, from) => {
      const text = C.toText(row, undefined, from);
      return text === C.toText({ k: 'unknown' }) ? 'next club not known' : text;
    };
    const previousText = row => {
      const text = C.fromText(row);
      return text === C.fromText({ k: 'unknown' }) ? 'previous club not known' : text;
    };

    /* A later next club is named with its season, not as the place he went straight to. */
    function departure(r) {
      const row = toRow(r), left = 'Left ' + club(r[2]);
      if (row.ts) return left + ', next at ' + C.clubName(r[4], r[5]) + ' in ' + T.season(row.ts) + during(r);
      const text = nextText(row, r[2]);
      if (row.k === 'retired' || text === 'next club not known') return left + ', ' + text + during(r);
      return left + ' ' + text.replace(/^to /, 'for ') + during(r);
    }

    /* `before` = the row of the line above: when that already says he left for the club in between, the arrival names only it. */
    function arrival(r, before) {
      let row = fromRow(r);
      const between = row.via;
      if (between && before && before[1] === 'out' && before[2] === row.f
          && C.clubName(before[4], before[5]) === C.clubName(between[0], between[1])) {
        row = { k: 'out', f: between[0], fn: between[1], via: null };
      }
      const text = previousText(row);
      return 'Joined ' + club(r[2]) + (text === 'previous club not known' ? ', ' : ' ') + text + during(r);
    }

    /* What the arrival `r` adds to the line of the departure `gone` just above, when the two tell one move: he arrived at
       the club the departure names, from the club left or the one he went through. null when they are two moves. */
    function joinedTo(gone, r) {
      const clubOf = (code, name) => C.clubName(code, name);
      const between = gone[7] && clubOf(gone[7][0], gone[7][1]);
      const from = r[4] || r[5] ? clubOf(r[4], r[5]) : null;
      if (!gone[4] || gone[4] !== r[2] || (gone[8] && gone[8] !== r[0]) || (r[4] !== gone[2] && !(between && from === between))) return null;
      const added = r[7] && !between && clubOf(r[7][0], r[7][1]);
      let text = added ? ', via ' + added : '';
      const joined = r[6] === 'during' && gone[6] !== 'during';
      if (gone[8]) text += r[6] === 'during' ? ' (joined during that season)' : '';
      else if (r[0] > gone[0]) text += '; played for them in the EuroLeague from ' + T.season(r[0]);
      else if (joined) text += ' (joined during the season)';
      return text;
    }

    /* A player's career in moves, oldest first: [{season, text}]. A move between two EuroLeague clubs is stored as a departure
       and an arrival of the same season, and is one line; the two need not have the same `k`, when one of the clubs was not in
       the EuroLeague the season before. */
    function lines(code) {
      const rows = player(code), used = new Set();
      const partner = (r, at) => rows.findIndex((q, j) => j !== at && !used.has(j) && q[1] !== r[1] && q[0] === r[0]
        && q[2] === r[4] && q[4] === r[2]);
      const out = [];
      let before = null;   // the row of the line above, when that line is a departure on its own
      rows.forEach((r, i) => {
        if (used.has(i)) return;
        used.add(i);
        const j = r[4] ? partner(r, i) : -1;
        if (j < 0) {
          const added = before && r[1] === 'in' ? joinedTo(before, r) : null;
          if (added !== null) {
            out[out.length - 1].text += added;
            before = null;
            return;
          }
          out.push({ season: r[0], text: r[1] === 'out' ? departure(r) : arrival(r, before) });
          before = r[1] === 'out' ? r : null;
          return;
        }
        used.add(j);
        before = null;
        const [left, joined] = r[1] === 'out' ? [r, rows[j]] : [rows[j], r];
        const row = toRow(left);
        out.push({ season: r[0], text: club(left[2]) + ' ' + C.toText({ ...row, via: row.via || via(joined[7]) }) + during(left, joined) });
      });
      return out;
    }

    /* The Careers card; '' without moves. */
    function careerHtml(code) {
      const all = lines(code);
      if (!all.length) return '';
      const list = items => '<ol class="mv-list">' + items.map(l => '<li><span>' + T.season(l.season) + '</span><span>' + esc(l.text) + '</span></li>').join('') + '</ol>';
      return '<h2 class="card-title">Moves</h2><p class="card-sub">Into, within and out of the EuroLeague, since ' + T.season(T.FIRST) + '.</p>'
        + list(all.slice(0, SHOWN))
        + (all.length > SHOWN ? '<details><summary>Show ' + (all.length - SHOWN) + ' more</summary>' + list(all.slice(SHOWN)) + '</details>' : '');
    }

    /* ── Clubs ── */

    /* C.clubLists, with the players nobody can place kept apart from the arrivals: `unsure`. */
    function groups(entry) {
      const lists = C.clubLists(entry);
      const unsure = lists.unsure || entry.there.filter(r => r.k === 'unknown');
      return { ins: lists.ins.filter(r => !unsure.includes(r)), outs: lists.outs, already: lists.already, unsure };
    }

    const playerLink = r => PlayerLinks.link(r.n, PlayerNames.full(r.n), { code: r.c });
    const when = r => { const w = C.whenText(r.w); return w ? ' <small>' + w + '</small>' : ''; };

    /* "In and out" of one team-season; '' when there is nothing to say. */
    function clubHtml(entry, season) {
      const { ins, outs, already, unsure } = groups(entry);
      if (!ins.length && !outs.length && !already.length && !unsure.length) return '';
      const open = !!index && season === index.season && !index.over;
      const keepAll = open && C.tooYoung([entry]);
      const item = text => r => '<li>' + playerLink(r) + ' <span>' + esc(text(r)) + when(r) + '</span></li>';
      const arrived = item(previousText), left = item(r => nextText(r, entry.c));
      const part = (label, rows, item, none) => {
        const { shown, more } = C.fold(rows, keepAll);
        const list = items => '<ul class="mv-moves">' + items.map(item).join('') + '</ul>';
        return '<div><h3>' + label + ' (' + rows.length + ')</h3>' + (shown.length ? list(shown) : '')
          + (more.length ? '<details class="mv-more"><summary>' + (shown.length ? 'and ' : '') + more.length + ' more <small>under ' + C.FOLD_UNDER
            + ' games</small></summary>' + list(more) + '</details>' : '')
          + (rows.length ? '' : '<p class="cl-lead">' + none + '</p>') + '</div>';
      };
      const names = (label, rows) => (rows.length ? '<div class="mv-also"><b>' + label + ':</b><ul>' + rows.map(r => '<li>' + playerLink(r) + '</li>').join('') + '</ul></div>' : '');
      return '<h2 id="cl-moves-h">In and out</h2><p class="cl-lead">Who arrived for ' + T.season(season) + ' and who had gone' + (open ? ', so far' : '') + '. '
        + '<a href="' + esc(C.url({ season, team: entry.c })) + '">On the Transfers page &rarr;</a></p>'
        + '<div class="cl-two">' + part('In', ins, arrived, C.noArrivals(open))
        + part('Out', outs, left, C.noDepartures(entry.new, open)) + '</div>'
        + names('Already at the club', already) + names('Not known whether already at the club', unsure);
    }

    return {
      get ready() { return askPlayers(); },
      player, clubSeason, has, lines, careerHtml, groups, clubHtml,
    };
  }

  if (typeof window !== 'undefined' && typeof fetch === 'function') {
    window.Moves = createMoves(url => fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }));
  }

  if (typeof module === 'object' && module.exports) module.exports = { createMoves };
})();
