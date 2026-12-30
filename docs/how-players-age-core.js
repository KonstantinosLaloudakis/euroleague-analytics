/* How Players Age: the head tiles, curves, change bars and record lists of docs/data/aging.json (build_aging.py).
   No DOM, and no finding worked out. Browser global PlayersAgeCore, after constants.js; also exported for Node. */
(function () {
  'use strict';

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { seasonLabel, PLOTLY_THEME };

  const COLOR = '#a855f7';
  const BAND = 'rgba(168,85,247,0.2)';
  const MUTED = '#9ca3af';
  const PEAK = 27;                      // the age the curves are measured against (aging.PEAK)
  const TEXT_AGES = [20, 31, 35];       // the ages a chart's text gives

  const list = (key, label, head) => ({ key, label, head });
  const LISTS = [list('play', 'To play', null), list('pts10', '10 points', 'Points'), list('pts20', '20 points', 'Points'),
    list('pts30', '30 points', 'Points'), list('reb10', '10 rebounds', 'Rebounds'), list('ast10', '10 assists', 'Assists')];
  const ENDS = ['young', 'old'];
  const SKILL_LABELS = { pts: 'Points', reb: 'Rebounds', ast: 'Assists', stl: 'Steals', blk: 'Blocks', fg3a: 'Threes tried',
    fta: 'Free throws tried' };
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function headTiles(data) {
    const rows = data.rows.filter(r => r.s !== data.current);
    if (!rows.length) return [];
    const first = rows[0], last = rows[rows.length - 1];
    return [['Average age', r => r.avg.toFixed(1)], ['Minutes of players up to 24', r => r.u24.toFixed(1) + '%'],
      ['Minutes of players 30 and over', r => r.o30.toFixed(1) + '%'], ['Players of 35 or more', r => String(r.n35)]]
      .map(([label, show]) => ({ label, from: show(first), to: show(last),
        fromSeason: K.seasonLabel(first.s), toSeason: K.seasonLabel(last.s) }));
  }

  /* ── Curves ── */

  const CURVES = {
    min: { digits: 1, more: n => n + ' minutes', suffix: '' },
    pts: { digits: 0, more: n => n + '%', suffix: '%' },
    impact: { digits: 1, more: n => n + ' points of impact', suffix: '' },
  };

  function difference(v, age, unit) {
    if (age === PEAK) return 'the age the others are set against';
    const size = Math.abs(v).toFixed(unit.digits);
    return Number(size) === 0 ? 'the same as at ' + PEAK : unit.more(size) + (v > 0 ? ' more' : ' less') + ' than at ' + PEAK;
  }

  /* One statistic by age: the line, the range that luck gives as a band, a line at PEAK's level. `label` heads `text`,
     the chart in words. small = a narrow chart. */
  function curveSpec(data, key, { small = false, label = '' } = {}) {
    const { v, e } = data.curves[key], x = data.ages, unit = CURVES[key];
    const high = v.map((y, i) => y + e[i]), low = v.map((y, i) => y - e[i]);
    const bottom = Math.min(0, ...low), top = Math.max(0, ...high), room = (top - bottom) || 1;
    const hover = v.map((y, i) => (x[i] === PEAK ? difference(y, x[i], unit)
      : difference(y, x[i], unit) + ' (luck: ±' + e[i].toFixed(unit.digits) + ')'));
    const edge = y => ({ x, y, type: 'scatter', mode: 'lines', line: { width: 0 }, hoverinfo: 'skip' });
    const traces = [edge(high), Object.assign(edge(low), { fill: 'tonexty', fillcolor: BAND }),
      { x, y: v, type: 'scatter', mode: 'lines+markers', line: { color: COLOR, width: 2 }, marker: { color: COLOR, size: small ? 4 : 6 },
        customdata: hover, hovertemplate: 'Age %{x}: %{customdata}<extra></extra>' }];
    const theme = JSON.parse(JSON.stringify(K.PLOTLY_THEME));
    const layout = Object.assign(theme, {
      margin: { t: 8, r: 8, b: 40, l: 38 }, showlegend: false, hovermode: 'x', dragmode: false,
      xaxis: Object.assign(theme.xaxis, { range: [x[0] - 0.5, x[x.length - 1] + 0.5], tick0: x[0], dtick: 4, showgrid: false,
        fixedrange: true, title: { text: 'Age', standoff: 4 } }),
      yaxis: Object.assign(theme.yaxis, { range: [bottom - 0.06 * room, top + 0.12 * room], nticks: 6, ticksuffix: unit.suffix,
        zeroline: false, fixedrange: true }),
      shapes: [{ type: 'line', xref: 'paper', yref: 'y', x0: 0, x1: 1, y0: 0, y1: 0, line: { color: MUTED, width: 1 } }],
      annotations: [{ xref: 'paper', yref: 'y', x: 1, y: 0, xanchor: 'right', yanchor: 'bottom', showarrow: false,
        font: { size: 12, color: MUTED }, text: 'age ' + PEAK }],
    });
    const said = TEXT_AGES.filter(age => x.includes(age)).map(age => 'Age ' + age + ': ' + difference(v[x.indexOf(age)], age, unit));
    return { data: traces, layout, text: label + ' against age ' + PEAK + '. ' + said.join('; ') + '.' };
  }

  /* ── The changes from 27 to 33 ── */

  const signed = (v, digits = 0, suffix = '%') => {
    const size = Math.abs(v).toFixed(digits);
    return (Number(size) ? (v < 0 ? '−' : '+') : '') + size + suffix;
  };

  /* kind = 'skills', 'eras' (points per minute, %) or 'eraMin' (minutes a game of the same periods). share = the bar's
     length, 1 for the largest change of the group. */
  function changeRows(data, kind) {
    const minutes = kind === 'eraMin';
    const rows = (data[minutes ? 'eras' : kind] || []).map(r => (minutes ? Object.assign({}, r, r.min) : r));
    const most = Math.max(0, ...rows.map(r => Math.abs(r.v))) || 1;
    return rows.map(r => ({ label: kind === 'skills' ? SKILL_LABELS[r.k] || r.k : K.seasonLabel(r.from) + ' to ' + K.seasonLabel(r.to),
      text: minutes ? signed(r.v, 1, '') + ' ±' + r.e.toFixed(1) : signed(r.v) + ' ±' + Math.round(r.e),
      share: Math.abs(r.v) / most, gain: r.v > 0 }));
  }

  /* ── Youngest and oldest ── */

  const count = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');
  const ageText = (years, days) => count(years, 'year') + (days ? ' ' + count(days, 'day') : '');
  const dateText = day => {
    const [y, m, d] = day.split('-').map(Number);
    return d + ' ' + MONTHS[m - 1] + ' ' + y;
  };

  function listRows(data, key, end) {
    return (((data.lists || {})[key] || {})[end] || []).map((r, i) => ({ rank: i + 1, code: r.c, name: r.n, age: ageText(r.y, r.d),
      value: r.v === undefined ? null : r.v, team: r.t, opp: r.o, season: r.s, comp: r.comp || null, date: dateText(r.dt),
      current: r.s === data.current }));
  }

  /* ── The address: ?list=pts20&end=old ── */

  function parseQuery(search) {
    const p = new URLSearchParams(search);
    const key = p.get('list'), end = p.get('end');
    return { list: LISTS.some(l => l.key === key) ? key : LISTS[0].key, end: ENDS.includes(end) ? end : ENDS[0] };
  }

  /* `search` with the choice in it; the first list and end are left out, other parameters stay. */
  function query(search, state) {
    const p = new URLSearchParams(search);
    for (const [name, value, first] of [['list', state.list, LISTS[0].key], ['end', state.end, ENDS[0]]]) {
      if (value === first) p.delete(name);
      else p.set(name, value);
    }
    const s = p.toString();
    return s ? '?' + s : '';
  }

  const api = { LISTS, headTiles, curveSpec, changeRows, listRows, ageText, parseQuery, query };
  if (typeof window !== 'undefined') window.PlayersAgeCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
