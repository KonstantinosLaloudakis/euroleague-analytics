# Compact page header — design

Approved 2026-12-09. Backlog item 4 in `superpowers/ui-ux-backlog.md`.

## Why

Three header styles exist: a centered gradient `<header>` on 15 pages (~230px before any data), bespoke left-aligned
headings on Records, Lineups and Title Race, and no heading on Compare, Careers and Series. Emoji in titles render as
gradient blocks because `header h1` fills text with a clipped gradient (`-webkit-text-fill-color: transparent`), which
also paints the emoji glyphs. The site is shared publicly; every page's first screen should show data, not a banner.

## Goals

- One compact, left-aligned header on all 19 pages, about 80px tall on desktop.
- No emoji in any page title, including titles set from JS.
- Header aligned with each page's content column.

## Non-goals

- Season Hub content (intro text, vanity stats): moved below the header unchanged; its redesign is backlog item 5.
- Nav, footer, banners, page content.

## Approaches

- **Left-aligned compact header inside `<main>` (chosen).** Sits in each page's content column, so it lines up with
  the tables and cards below; reads like a reference site.
- **Compact centered header** (closest to today's look). Rejected by the owner in favor of left-aligned.
- **Header rendered by `nav.js` from data attributes.** Rejected: titles belong in the HTML (no-JS, crawlers), and
  pages' JS already targets header elements by ID.

## Design

Markup, the first element inside `<main>` on every page (banners that precede it today stay where they are):

```html
<header class="page-head">
  <div class="page-head-row">
    <h1>Game Recap</h1>
    <p id="last-updated" class="last-updated" style="display:none"></p>   <!-- only on pages that have it today -->
  </div>
  <p class="subtitle">Round-by-round results · box scores · top performers · Oracle accuracy</p>
</header>
```

- Style in `style.css` only (`.page-head`, `.page-head-row`; `header h1` rules replaced): title 1.5rem Outfit 800 with
  the existing gradient; subtitle one muted line (~0.85rem); `last-updated` right-aligned on the title row; bottom
  border `var(--border)` and ~1rem margin below; no background band. Phones (≤640px): title ~1.25rem, the row wraps
  so `last-updated` sits under the title.
- Existing IDs that JS writes to are kept: `last-updated`, `pace-title`, `pace-sub`, `playoffs-subtitle`,
  `chase-title`. `playoffs.js` selects `header h1` / `header .subtitle`; keep those working.
- Emoji removed from page titles in HTML and in `title-race.js` and `playoffs.js` title strings.
- Bespoke heading CSS removed from Records (`.page-header`), Lineups (`.lineups-header`, `.lineups-title`) and Title
  Race (`.chase-header`, `.chase-title`), which use the shared header instead.
- Compare, Careers (`player.html`) and Series get a header with the page name and a short subtitle. On Careers it sits
  above the breadcrumb and player hero.
- A test (`tests/test_page_header.py`) checks every page has exactly one `<header class="page-head">` inside `<main>`
  with exactly one `h1`, and that no page title (HTML `h1`) contains an emoji.

## Left to the builder

- Exact subtitle wording for Compare, Careers and Series (one line, same tone as the others).
- Sentence-case vs title-case subtitles: keep each page's current wording.
