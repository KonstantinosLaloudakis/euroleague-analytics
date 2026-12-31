/* Home Court: the head tiles, rows, chart specs and pictures of docs/data/home_court.json (build_home_court.py).
   No DOM, and no finding worked out. Browser global HomeCourtCore, after constants.js (and share-card.js for the
   pictures); also exported for Node. */
(function () {
  'use strict';

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js')
    : { seasonLabel, PLOTLY_THEME, isFiba, TEAM_NAMES };

  const COLOR = '#a855f7';
  const TEXT = '#f0f0f5';
  const MUTED = '#9ca3af';
  const BAND = 'rgba(255,255,255,0.07)';
  const SO_FAR = 'so far';
  const NOT_KNOWN = 'not known';
  const NO_SPECTATORS = 'mostly without spectators';
  const TICK_ROOM = 64;   // pixels a season's name needs under a chart
  /* What the page and the pictures call their charts and groups of rows. */
  const EDGE_LABEL = 'Points a game more than the visitors, by season';
  const CROWD_LABEL = 'Average crowd by season. A gap = not known.';
  const SOURCE_LABELS = { points: 'Points a game more than the visitors', quarters: 'By quarter' };
  const FROM_ZERO = 'The scale starts at 0.';

  /* ── Numbers: the file has more decimals than are shown, so each is rounded once, here ── */

  const one = v => {
    const s = Math.abs(v).toFixed(1);
    return (v < 0 && Number(s) ? '−' : '') + s;
  };
  const rangeText = (v, e) => (v === null ? '–' : one(v) + (e === null ? '' : ' ±' + one(e)));
  /* For a figure against a level: above it has its "+". */
  const againstText = (v, e) => (Number(v.toFixed(1)) > 0 ? '+' : '') + rangeText(v, e);
  const winText = (win, e) => Math.round(win) + '%' + (e === undefined ? '' : ' ±' + Math.round(e));
  const crowdText = n => (n === null ? NOT_KNOWN : n.toLocaleString('en-US'));

  /* The league's own rows: the SuproLeague's is a second one for its season, which only the table shows. */
  const completed = data => data.rows.filter(r => !r.comp && r.s !== data.current);
  const playing = data => data.rows.find(r => !r.comp && r.s === data.current) || null;

  /* Said wherever the average of the season without crowds stands alone: most of its games report none. */
  const fromFew = r => 'of the ' + Math.floor(r.known) + '% of games that report a crowd';

  /* ── Tiles ── */

  function headTiles(data) {
    const span = data.spans.new, last = completed(data).at(-1), top = data.largest[0];
    const tiles = [];
    if (span) {
      const since = 'since ' + K.seasonLabel(span.from);
      tiles.push({ label: 'Home wins', value: winText(span.win), sub: since },
        { label: 'Points a game more than the visitors', value: rangeText(span.v, span.e), sub: since });
    }
    if (last) {
      const few = last.s === data.no_crowds && last.crowd !== null ? ', ' + fromFew(last) : '';
      tiles.push({ label: 'Average crowd', value: crowdText(last.crowd), sub: K.seasonLabel(last.s) + few });
    }
    if (top) tiles.push({ label: 'Largest crowd', value: crowdText(top.crowd), sub: K.seasonLabel(top.s), club: top.c });
    return tiles;
  }

  /* ── Charts by season ── */

  function baseLayout(labels, width, yaxis) {
    const every = Math.ceil(labels.length / Math.max(1, Math.floor(width / TICK_ROOM)));
    const ticks = labels.filter((_, i) => i % every === 0);
    const theme = JSON.parse(JSON.stringify(K.PLOTLY_THEME));
    return Object.assign(theme, {
      margin: { t: 8, r: 46, b: 34, l: 36 }, showlegend: false, hovermode: 'closest', dragmode: false, shapes: [], annotations: [],
      xaxis: Object.assign(theme.xaxis, { type: 'category', categoryorder: 'array', categoryarray: labels,
        range: [-0.7, labels.length - 0.5], tickvals: ticks, ticktext: ticks, tickangle: 0, showgrid: false, fixedrange: true,
        ticks: 'outside', ticklen: 7, tickcolor: 'transparent' }),   // clear of the lowest y label
      yaxis: Object.assign(theme.yaxis, { nticks: 6, zeroline: false, fixedrange: true }, yaxis),
    });
  }

  const note = (x, text, more) => Object.assign({ xref: 'x', yref: 'paper', x, y: 1, yanchor: 'top', showarrow: false,
    font: { size: 12, color: MUTED }, text }, more);

  /* The season being played: an open dot that says so. */
  const openDot = (season, y, text, more) => Object.assign({ name: 'current', x: [K.seasonLabel(season)], y: [y], type: 'scatter',
    mode: 'markers+text', marker: { symbol: 'circle-open', size: 9, color: COLOR, line: { width: 2, color: COLOR } },
    text: [SO_FAR], textposition: 'middle right', textfont: { color: MUTED, size: 12 }, cliponaxis: false,
    customdata: [text], hovertemplate: '<b>%{x} ' + SO_FAR + '</b><br>%{customdata}<extra></extra>' }, more);

  const errorBars = rows => ({ type: 'data', array: rows.map(r => r.e || 0), color: COLOR, thickness: 1.5, width: 0 });
  const HOVER = '<b>%{x}</b><br>%{customdata}<extra></extra>';

  /* Points a game by season: a dot and its range for each, the averages of the 1990s and since as lines over their own
     seasons, the season without crowds marked. width = the chart's box in pixels. */
  function edgeSpec(data, { width = 1100 } = {}) {
    const rows = completed(data), now = playing(data);
    const all = (now ? rows.concat(now) : rows), labels = all.map(r => K.seasonLabel(r.s));
    const said = r => rangeText(r.v, r.e) + ' points a game<br>home wins ' + winText(r.win)
      + (r.s === data.no_crowds ? '<br>' + NO_SPECTATORS : '');
    const size = width < 640 ? 5 : 7;
    const traces = [{ name: 'completed', x: labels.slice(0, rows.length), y: rows.map(r => r.v), type: 'scatter', mode: 'markers',
      marker: { color: COLOR, size, symbol: rows.map(r => (r.s === data.no_crowds ? 'diamond-open' : 'circle')) },
      error_y: errorBars(rows), customdata: rows.map(said), hovertemplate: HOVER }];
    if (now) traces.push(openDot(now.s, now.v, said(now), { error_y: errorBars([now]) }));

    const low = Math.min(0, ...all.map(r => r.v - (r.e || 0)));
    const high = Math.max(1, ...all.map(r => r.v + (r.e || 0)));
    const layout = baseLayout(labels, width, { range: [low, 1.25 * high] });

    /* The first average is named from its left end, the last from its right: they stay apart on a phone. */
    const averages = [['old', 'left', MUTED, 'dash', () => '1990s: '],
      ['new', 'right', TEXT, 'dot', s => 'since ' + K.seasonLabel(s.from) + ': ']];
    for (const [key, side, color, dash, name] of averages) {
      const span = data.spans[key];
      if (!span) continue;
      const own = rows.map((r, i) => (r.s >= span.from && r.s <= span.to ? i : -1)).filter(i => i >= 0);
      if (!own.length) continue;
      layout.shapes.push({ type: 'line', xref: 'x', yref: 'y', x0: own[0] - 0.4, x1: own.at(-1) + 0.4, y0: span.v, y1: span.v,
        line: { color, width: 2, dash } });
      layout.annotations.push(note(side === 'left' ? own[0] : own.at(-1), name(span) + one(span.v),
        { xanchor: side, font: { size: 12, color } }));
    }
    const empty = rows.findIndex(r => r.s === data.no_crowds);
    if (empty >= 0) {
      layout.shapes.push({ type: 'rect', xref: 'x', yref: 'paper', x0: empty - 0.5, x1: empty + 0.5, y0: 0, y1: 0.85,
        line: { width: 0 }, fillcolor: BAND, layer: 'below' });
      layout.annotations.push(note(empty, 'no crowds', { y: 0, yanchor: 'bottom' }));
    }
    return { data: traces, layout };
  }

  /* Average crowd by season. A season without a known average is a gap. */
  function crowdSpec(data, { width = 1100 } = {}) {
    const rows = completed(data), now = playing(data);
    const labels = (now ? rows.concat(now) : rows).map(r => K.seasonLabel(r.s));
    const said = r => crowdText(r.crowd) + (r.s !== data.no_crowds ? '' : '<br>' + NO_SPECTATORS
      + (r.crowd === null ? '' : '<br>average ' + fromFew(r)));
    const traces = [{ name: 'completed', x: labels.slice(0, rows.length), y: rows.map(r => r.crowd), type: 'scatter',
      mode: 'lines+markers', connectgaps: false, line: { color: COLOR, width: 2.5 },
      marker: { color: COLOR, size: width < 640 ? 4 : 6, symbol: rows.map(r => (r.s === data.no_crowds ? 'diamond-open' : 'circle')) },
      customdata: rows.map(said), hovertemplate: HOVER }];
    if (now && now.crowd !== null) traces.push(openDot(now.s, now.crowd, said(now)));

    const high = Math.max(1, ...rows.concat(now || []).map(r => r.crowd || 0));
    const layout = baseLayout(labels, width, { range: [0, 1.1 * high], tickformat: '~s' });
    const empty = rows.findIndex(r => r.s === data.no_crowds);
    if (empty >= 0 && rows[empty].crowd !== null) layout.annotations.push(note(empty, 'mostly no crowds', { y: 0, yanchor: 'bottom' }));
    return { data: traces, layout };
  }

  /* ── Rows drawn in HTML: places on a scale, 0 to 1 ── */

  function place(v, e, min, max) {
    const at = x => Math.min(1, Math.max(0, (x - min) / ((max - min) || 1)));
    return { dot: at(v), from: at(v - (e || 0)), to: at(v + (e || 0)), zero: at(0) };
  }

  const reach = rows => Math.max(0, ...rows.filter(r => r.v !== null).map(r => Math.abs(r.v) + (r.e || 0))) || 1;

  /* The three kinds of scoring and the four quarters. share = the bar's length, 1 for the largest of its own group. */
  function sourceRows(data) {
    const bars = pairs => {
      const most = Math.max(0, ...pairs.map(([, x]) => Math.abs(x.v))) || 1;
      return pairs.map(([label, x]) => ({ label, text: rangeText(x.v, x.e), share: Math.abs(x.v) / most }));
    };
    const s = data.sources;
    return { points: bars([['Two-pointers', s.two], ['Threes', s.three], ['Free throws', s.ft]]),
      quarters: bars(s.quarters.map((q, i) => [['1st', '2nd', '3rd', '4th'][i] + ' quarter', q])) };
  }

  /* The season without crowds beside the seasons around it, in wins and in points. fromZero = the scale of a pair starts
     at 0, which it does unless a range reaches below it. */
  function closedRows(data) {
    const { closed, around } = data.spans;
    if (!closed || !around) return [];
    const range = ([a, b]) => K.seasonLabel(a) + (a === b ? '' : ' to ' + K.seasonLabel(b));
    const names = [K.seasonLabel(closed.from), around.blocks.map(range).join(' and ')];
    return [['Home wins', 'win', 'win_e', winText], ['Points a game', 'v', 'e', rangeText]].map(([label, v, e, show]) => {
      const spans = [closed, around], max = Math.max(...spans.map(s => s[v] + s[e]));
      const min = Math.min(0, ...spans.map(s => s[v] - s[e]));
      return { label, fromZero: min === 0,
        rows: spans.map((s, i) => Object.assign({ label: names[i], text: show(s[v], s[e]) }, place(s[v], s[e], min, max))) };
    });
  }

  /* The five groups of crowds. The one around the usual crowd is what the others are compared with: it has no range. */
  function groupRows(data) {
    const most = reach(data.groups);
    return data.groups.map(g => {
      const usual = g.lo < 100 && (g.hi === null || g.hi > 100);
      const range = g.lo === 0 ? 'Under ' + g.hi + '%' : g.hi === null ? g.lo + '% and more' : g.lo + ' to ' + g.hi + '%';
      const where = g.v === null ? { dot: null, from: null, to: null, zero: null } : place(g.v, g.e, -most, most);
      return Object.assign({ label: range, usual, n: g.n, winText: g.win === null ? '–' : winText(g.win), winShare: (g.win || 0) / 100,
        edgeText: g.v === null ? '–' : usual ? 'usual' : againstText(g.v, g.e) }, where);
    });
  }

  /* The clubs in the file's order, which is by name; all on one scale with the league's edge in the middle. */
  function clubRows(data) {
    const most = reach(data.clubs);
    return data.clubs.map(c => Object.assign({ code: c.c, n: c.n, text: againstText(c.v, c.e) }, place(c.v, c.e, -most, most)));
  }

  /* ── Pictures ── */

  /* One row a club that played at home games abroad, in the order of its first season. */
  function abroadRows(data) {
    const clubs = new Map();
    for (const r of data.abroad.rows.slice().sort((a, b) => a.s - b.s)) {
      if (!clubs.has(r.c)) clubs.set(r.c, { n: 0, w: 0, cities: new Set() });
      const club = clubs.get(r.c);
      club.n += r.n;
      club.w += r.w;
      club.cities.add(r.city);
    }
    return [...clubs].map(([code, c]) => ({ label: K.TEAM_NAMES[code] || code, sub: [...c.cities].join(', '),
      text: c.n + (c.n === 1 ? ' game, ' : ' games, ') + c.w + ' won' }));
  }

  /* The picture of each finding (share-card.js), by its key. The figures that start with the box scores are the league's
     alone, whatever the first season of the file. */
  function cards(data) {
    const share = typeof module !== 'undefined' && module.exports ? require('./share-card.js') : window.ShareCard;
    const chart = (label, spec) => () => ({ plots: [{ label, spec: width => spec(data, { width }) }] });
    const fiba = K.isFiba(data.first);
    return share.findingCards('Home Court', data.parts, [
      ['worth', fiba, chart(EDGE_LABEL, edgeSpec)],
      ['sources', false, () => {
        const rows = sourceRows(data);
        return { groups: ['points', 'quarters'].map(key => ({ label: SOURCE_LABELS[key], rows: rows[key] })) };
      }],
      ['closed', false, () => {
        const pairs = closedRows(data);
        return { lead: pairs.every(p => p.fromZero) ? FROM_ZERO : '', groups: pairs.map(p => ({ label: p.label, rows: p.rows })) };
      }],
      /* only the comparison that allows for the opponent: home wins alone would mislead without the page beside them */
      ['crowds', false, () => ({ groups: [{ rows: groupRows(data).map(g => Object.assign({}, g,
        { label: g.label + ' of the usual crowd', text: g.edgeText })) }] })],
      ['abroad', ((data.abroad || {}).rows || []).some(r => K.isFiba(r.s)), () => ({ groups: [{ rows: abroadRows(data) }] })],
      ['clubs', fiba, () => ({ groups: [{ rows: clubRows(data).map(r => Object.assign({}, r,
        { label: K.TEAM_NAMES[r.code] || r.code })) }] })],
      ['attendance', fiba, chart(CROWD_LABEL, crowdSpec)],
    ]);
  }

  const api = { EDGE_LABEL, CROWD_LABEL, SOURCE_LABELS, FROM_ZERO, rangeText, winText, crowdText, headTiles, edgeSpec, crowdSpec,
    sourceRows, closedRows, groupRows, clubRows, cards };
  if (typeof window !== 'undefined') window.HomeCourtCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
