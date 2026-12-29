import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
INDEX = (DOCS / "index.html").read_text(encoding="utf-8")


def test_index_has_hub_latest_and_new_subtitle():
    assert 'id="hub-latest"' in INDEX
    assert "hero-stats" not in INDEX and "hero-intro" not in INDEX
    assert "Independent analytics for every EuroLeague season since 2000-01" in INDEX


def test_hub_latest_loaded_after_logos_and_links():
    order = [INDEX.index(f'src="{s}"') for s in ("team-logos.js", "player-links.js", "hub-latest.js")]
    assert order == sorted(order)


def test_hub_hooks_section_and_script_order():
    assert INDEX.index('id="hub-hooks"') > INDEX.index('id="hub-latest"')
    order = [INDEX.index(f'src="{s}"') for s in ("player-links.js", "hub-latest.js", "hub-hooks.js")]
    assert order == sorted(order)


def test_hub_hooks_fetches_only_its_two_files():
    txt = (DOCS / "hub-hooks.js").read_text(encoding="utf-8")
    fetched = re.findall(r"'(data/[^']+)'", txt)
    assert sorted(fetched) == ["data/current/on_this_day.json", "data/current/round_hooks.json"]


def test_about_still_has_stats():
    about = (DOCS / "about.html").read_text(encoding="utf-8")
    assert "5,000+" in about and "2M+" in about


def test_hub_does_not_fetch_heavy_files():
    scripts = re.findall(r'<script[^>]+src="([^"]+\.js)"', INDEX)
    for s in scripts:
        p = DOCS / s
        if p.exists():
            txt = p.read_text(encoding="utf-8")
            for bad in ("game_recaps.json", "game_winners.json", "comebacks.json"):
                assert bad not in txt, (s, bad)
