import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_awards_page_shell_and_scripts_in_order():
    html = _read("awards.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "player-links.js", "team-logos.js", "club-links.js", "season-links.js",
             "error-state.js", "clubs-core.js", "club-ui.js", "awards-core.js", "awards.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_awards_never_call_a_vote_wrong():
    about = _read("about.html")
    section = about[about.index('id="awards"'):]
    section = section[:section.index('class="about-back"')]
    for text in (_read("awards.html"), _read("awards.js"), _read("awards-core.js"), section):
        assert not re.search(r"snub|should have|robbed|deserved", text, re.I)


def test_awards_are_reachable():
    assert re.search(r"'records\.html', text: 'All-Time Records',[^}]*\},\s*\{ href: 'awards\.html', text: 'Awards'", _read("nav.js"))
    assert re.search(r'href="awards\.html"[^>]*>Past MVPs<', _read("mvp.html"))
    about = _read("about.html")
    assert 'href="#awards"' in about and 'href="awards.html"' in about


def test_every_listed_coach_has_a_coach_page():
    rows = json.loads(_read("data/awards/index.json"))["rows"]
    missing = {r["c"] for r in rows if r["a"] == "coach" and r["c"] and not (DOCS / "data" / "coaches" / f"{r['c']}.json").exists()}
    assert not missing


def test_about_states_the_title_rule_as_far_as_we_can_see_it():
    about = (Path(__file__).resolve().parent.parent / "docs" / "about.html").read_text(encoding="utf-8")
    assert "the last EuroLeague club he or she played for that season" in about
    assert "for a club outside the EuroLeague still counts" in about
