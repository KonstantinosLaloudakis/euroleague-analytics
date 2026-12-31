"""Static checks for the career page's game-log cards."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
HTML = (DOCS / "player.html").read_text(encoding="utf-8")
JS = (DOCS / "player.js").read_text(encoding="utf-8")


def _srcs():
    return re.findall(r'<script[^>]+src="([^"?]+)', HTML)


def test_scripts_load_in_order():
    s = _srcs()
    for name in ("constants.js", "team-logos.js", "career-games.js"):
        assert name in s, name
        assert s.index(name) < s.index("player.js"), name
    assert s.index("constants.js") < s.index("team-logos.js")


def test_player_js_fetches_game_file_without_hardcoded_season():
    assert "data/players/" in JS
    assert not re.search(r"\b202[5-9]\b", JS)


def test_box_rows_get_dagger_and_footnote():
    assert "source === 'box'" in JS
    assert "\\u2020" in JS or "\u2020" in JS or "&dagger;" in JS
    assert "From box scores; not in the official season stats" in JS


def test_cards_use_shared_helpers():
    for needle in ("CareerGames.", "TeamLogos.html", "replay.html?season="):
        assert needle in JS, needle


def test_opponent_code_next_to_logo_and_blank_split_header():
    assert "gc-opp-code" in JS
    assert "TeamLogos.html(g.opp" not in JS and "TeamLogos.html(r.key" not in JS
    assert "['', 'label'], ['GP', 'gp']" in JS  # first split header stays blank
    assert "if (!h || !h.value)" in JS  # a high of 0, or none (PIR in the SuproLeague), is a dash


def test_projection_card_loads_its_core_first_and_sits_before_impact():
    s = _srcs()
    assert s.index("projections-core.js") < s.index("player.js")
    assert JS.index('id="pct-card"') < JS.index('id="projection-card"') < JS.index('id="impact-card"')
    assert "#projection-card[hidden]" in HTML


def test_career_image_button_is_the_last_thing_in_the_hero():
    s = _srcs()
    assert s.index("constants.js") < s.index("share-card.js") < s.index("player.js")
    hero = JS[JS.index("function renderHero"):JS.index("function renderChart")]
    assert re.search(r"ShareCard\.buttonHtml\('hero-card-image'.*\}\s*</div>`;\s*}", hero, re.S)
    assert hero.index("ShareCard.buttonHtml") > hero.index('class="hero-card-stats"')
    assert ".hero-card > .share-btn" in HTML


def test_career_image_waits_for_the_honours_and_is_named_for_the_player():
    wiring = JS[JS.index("function setupCareerImage"):JS.index("function renderChart")]
    assert "ShareCard.wire(" in wiring
    assert "Honours.ready" in wiring and "ShareCard.updatedDay()" in wiring
    assert "ShareCard.fileName(PlayerNames.surname(player.name), 'career')" in wiring
    assert "setupCareerImage(player, code)" in JS
    assert "player.code" not in wiring   # a career file has none
