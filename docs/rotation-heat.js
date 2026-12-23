// Rotation heatmap card, shared by the pages that show one. Uses RotationHeat (rotation-heat-core.js),
// fetchJSON/TEAM_NAMES/teamInk/seasonLabel (constants.js), PlayerNames and PlayerLinks.
//   RotationHeatCard.mount(root, {team, season, picker, heading, note, names, played}) -> promise, resolved after the first draw
//     root   an empty element the page styles as a card (class="stat-card", hidden); its content is replaced
//     season missing = the club's newest season with rotation data
//     picker false = no season select
//     heading level of the card's title: 3 unless the page's other cards use another
//     note   plain text shown under the card's lead
//     names  Map of player code -> name to show instead of the file's own (the same player can be spelled differently there)
//     played games the club played in that season: a line says so when fewer are charted (for use without the picker)
//   RotationHeatCard.season(season) -> promise of that season's summary, null when it fails; shared with the card
//   root stays hidden when the club has no rotation data (for the asked season). A season that fails to load says so in
//   the card when there is a picker to choose another; without the picker the card stays hidden.
(function () {
    const DIR = 'data/rotations/teams/';
    const seasonCache = new Map();   // season -> Promise<summary|null>
    let index = null;                // teams/index.json: {CODE: [seasons]}
    const cards = new WeakMap();     // root -> the latest mount on it; anything older is stale

    function loadSeason(s) {
        if (!seasonCache.has(s)) {
            seasonCache.set(s, fetchJSON(`${DIR}${s}.json`).catch(() => {
                seasonCache.delete(s);   // so that the next try asks again
                return null;
            }));
        }
        return seasonCache.get(s);
    }

    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
    }

    async function mount(root, { team, season, picker = true, heading = 3, note, names, played } = {}) {
        if (!cards.has(root)) bind(root);
        const card = { team, names, season: null, summary: null, all: false };
        cards.set(root, card);
        const stale = () => cards.get(root) !== card;
        root.hidden = true;
        root.dataset.team = team;
        delete root.dataset.season;
        try {
            if (!index) index = await fetchJSON(`${DIR}index.json`);
            const seasons = RotationHeat.seasonsFor(index, team);
            const first = season == null ? seasons[0] : Number(season);
            if (stale() || !seasons.includes(first)) return;
            const summary = await loadSeason(first);
            if (stale() || (!picker && !RotationHeat.rows(summary, team).length)) return;
            try { await PlayerLinks.ready; } catch (e) { /* plain names */ }
            if (stale()) return;
            build(root, picker ? seasons : null, first, Number(heading), note, coverage(summary, team, played));
            root.hidden = false;
            draw(root, card, first, summary);
        } catch (err) {
            console.warn('rotation card failed:', err);
        }
    }

    // Most games left out have play-by-play, but the substitutions in it don't add up to five players a side all game.
    function coverage(summary, team, played) {
        const t = summary && summary.teams && summary.teams[team];
        const games = t && t.games;
        if (!games || !(games < played)) return '';
        return `Covers ${games} of ${played} games. For the ${played - games === 1 ? 'other one' : 'others'}, `
            + 'the play-by-play was not enough to tell who was on court throughout.';
    }

    const nameOf = (card, p) => (card.names && card.names.get(p.code)) || p.name;

    function build(root, seasons, selected, level, note, covers) {
        root.innerHTML = `<div class="rh-head"><h${level}>Rotation</h${level}>`
            + (seasons ? '<select class="rh-season" aria-label="Season"></select>' : '') + '</div>'
            + '<p class="rh-note">Share of games each player was on court, minute by minute (regulation only, all phases). Brighter colour means more games.</p>'
            + (covers ? '<p class="rh-note rh-games"></p>' : '')
            + (note ? '<p class="rh-note rh-extra"></p>' : '')
            + '<p class="rh-note rh-approx" hidden>Approximate times: this season\'s feed recorded only whole minutes.</p>'
            + '<div class="rh-grid"></div>'
            + '<button type="button" class="rh-toggle" hidden></button>'
            + '<p class="rh-readout" aria-live="polite"></p>';
        if (covers) root.querySelector('.rh-games').textContent = covers;
        if (note) root.querySelector('.rh-extra').textContent = note;
        if (seasons) {
            const sel = root.querySelector('.rh-season');
            sel.innerHTML = seasons.map(s => `<option value="${s}">${seasonLabel(s)}</option>`).join('');
            sel.value = String(selected);
        }
    }

    function draw(root, card, season, summary) {
        Object.assign(card, { season, summary, all: false });
        root.dataset.season = String(season);
        root.querySelector('.rh-approx').hidden = !(summary && summary.approx);
        root.querySelector('.rh-readout').textContent = 'Tap a cell to read it.';
        paint(root, card);
    }

    function paint(root, card) {
        const { team, season, summary, all } = card;
        const grid = root.querySelector('.rh-grid');
        const toggle = root.querySelector('.rh-toggle');
        const list = RotationHeat.rows(summary, team, { all });
        if (!list.length) {
            grid.innerHTML = `<p class="rh-note">Rotation data for ${escapeHtml(TEAM_NAMES[team] || team)} in ${seasonLabel(season)} is unavailable right now.</p>`;
            toggle.hidden = true;
            return;
        }
        const ink = teamInk(team);
        const hidden = RotationHeat.hiddenCount(summary, team);
        let html = '<div class="rh-row rh-hdr"><span></span><div class="rh-q"><span>Q1</span><span>Q2</span><span>Q3</span><span>Q4</span></div>'
            + '<div class="rh-stats"><span>GP</span><span>GS</span><span>MPG</span></div></div>';
        list.forEach((p, i) => {
            const raw = nameOf(card, p);
            let cells = '';
            for (let m = 0; m < 40; m++) {
                const v = p.heat[m] || 0;
                const title = RotationHeat.cellText(PlayerNames.short(raw), m + 1, v);
                cells += v > 0
                    ? `<rect data-m="${m}" x="${m * 10}" y="0" width="10" height="12" fill="${ink}" fill-opacity="${(0.08 + 0.92 * v / 100).toFixed(2)}"><title>${escapeHtml(title)}</title></rect>`
                    : `<rect data-m="${m}" x="${m * 10}" y="0" width="10" height="12" fill="var(--border)" fill-opacity="0.25"><title>${escapeHtml(title)}</title></rect>`;
            }
            const seps = [100, 200, 300].map(x => `<line x1="${x}" y1="0" x2="${x}" y2="12" stroke="var(--bg-card)" stroke-width="1.5" pointer-events="none"/>`).join('');
            const name = PlayerLinks.link(raw, undefined, { code: p.code });
            html += `<div class="rh-row" data-i="${i}"><span class="rh-name">${name}</span>`
                + `<svg viewBox="0 0 400 12" preserveAspectRatio="none" role="img" aria-label="${escapeHtml(PlayerNames.full(raw))} minutes on court">${cells}${seps}</svg>`
                + `<div class="rh-stats"><span>${p.gp}</span><span>${p.gs}</span><span>${p.mpg.toFixed(1)}</span></div></div>`;
        });
        grid.innerHTML = html;
        if (hidden > 0) {
            toggle.hidden = false;
            toggle.textContent = all ? 'Hide players under 3 games' : `Show all (${hidden} more)`;
        } else {
            toggle.hidden = true;
        }
    }

    // Once per root: the listeners are on the root itself, so rebuilding its content keeps them.
    function bind(root) {
        function show(e, live) {
            const rect = e.target.closest && e.target.closest('rect[data-m]');
            if (!rect) return;
            const card = cards.get(root);
            const row = rect.closest('.rh-row');
            const p = RotationHeat.rows(card.summary, card.team, { all: card.all })[Number(row.dataset.i)];
            if (!p) return;
            const m = Number(rect.dataset.m);
            const readout = root.querySelector('.rh-readout');
            readout.setAttribute('aria-live', live ? 'polite' : 'off');
            readout.textContent = RotationHeat.cellText(PlayerNames.short(nameOf(card, p)), m + 1, p.heat[m] || 0);
        }
        root.addEventListener('click', e => {
            if (e.target.closest && e.target.closest('.rh-toggle')) {
                const card = cards.get(root);
                card.all = !card.all;
                paint(root, card);
            } else {
                show(e, true);
            }
        });
        root.addEventListener('mouseover', e => show(e, false));
        root.addEventListener('change', async e => {
            const sel = e.target.closest && e.target.closest('.rh-season');
            if (!sel) return;
            const card = cards.get(root), season = Number(sel.value);
            const summary = await loadSeason(season);
            if (cards.get(root) !== card || sel.value !== String(season)) return;   // stale
            draw(root, card, season, summary || { teams: {} });
        });
    }

    const api = { mount, season: loadSeason };
    if (typeof window !== 'undefined') window.RotationHeatCard = api;
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
