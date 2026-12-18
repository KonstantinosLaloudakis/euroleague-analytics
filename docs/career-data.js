// Career data for the Careers and Compare pages, loaded per player.
//   CareerData.player(code) -> Promise<player object | null>  (docs/data/careers/{code}.json; null when absent)
//   CareerData.index()      -> Promise<{players: [{code, name, current_team, seasons}], seasons: [years]}>
// The search list comes from search_index.json (the nav search already loads it), not from the
// 3 MB player_career_stats.json, which only the Records page still needs whole.
(function () {
  const CAREERS_URL = 'data/careers/';
  const SEARCH_INDEX_URL = 'data/current/search_index.json';

  // search_index.json -> the shape the pages use. Players are sorted by name, like the old career index.
  function indexFromSearch(search) {
    const rows = (search && search.players) || [];
    const players = rows.map(p => ({ code: p.c, name: p.n, current_team: p.t || '', seasons: p.s || 0 }))
      .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    const years = new Set();
    for (const p of rows) {
      if (p.f == null || p.l == null) continue;
      for (let y = p.f; y <= p.l; y++) years.add(y);
    }
    return { players, seasons: [...years].sort((a, b) => a - b) };
  }

  function make(fetchImpl) {
    const players = new Map();
    let index = null;
    function player(code) {
      if (!code) return Promise.resolve(null);
      if (!players.has(code)) {
        const p = fetchImpl(CAREERS_URL + encodeURIComponent(code) + '.json').then(r => {
          if (r.status === 404) return null;
          if (!r.ok) throw new Error(`HTTP ${r.status} loading career ${code}`);
          return r.json();
        });
        p.catch(() => players.delete(code));   // a failed load can be retried
        players.set(code, p);
      }
      return players.get(code);
    }
    function loadIndex() {
      if (!index) {
        index = fetchImpl(SEARCH_INDEX_URL).then(r => {
          if (!r.ok) throw new Error(`HTTP ${r.status} loading ${SEARCH_INDEX_URL}`);
          return r.json();
        }).then(indexFromSearch);
        index.catch(() => { index = null; });
      }
      return index;
    }
    return { player, index: loadIndex };
  }

  const api = { indexFromSearch, make };
  if (typeof window !== 'undefined') {
    const live = make((url) => fetch(url));
    window.CareerData = Object.assign({}, api, live);
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
