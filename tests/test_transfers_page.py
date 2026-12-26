import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _about():
    about = _read("about.html")
    section = about[about.index('id="transfers"'):]
    return section[:section.index('class="about-back"')]


def test_transfers_page_shell_and_scripts_in_order():
    html = _read("transfers.html")
    assert '<nav class="site-nav" id="site-nav" aria-label="Main"></nav>' in html
    assert re.search(r'<header class="page-head">.*id="last-updated".*</header>', html, re.S)
    order = ["names.js", "nav.js", "constants.js", "player-links.js", "team-logos.js", "club-links.js", "error-state.js",
             "clubs-core.js", "club-ui.js", "transfers-core.js", "transfers.js", "updated-stamp.js"]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)


def test_transfers_are_in_the_teams_menu_after_coaches():
    assert re.search(r"'coaches\.html', text: 'Coaches',[^}]*\},\s*\{ href: 'transfers\.html', text: 'Transfers'", _read("nav.js"))


def test_about_explains_the_page():
    about = _read("about.html")
    assert 'href="#transfers"' in about and 'href="transfers.html"' in about
    section = _about()
    for needed in ("Wikipedia", "CC BY-SA", "not known", "projection", "EuroCup", "bios"):
        assert needed in section, needed


def test_transfers_never_grade_a_signing():
    for text in (_read("transfers.html"), _read("transfers.js"), _read("transfers-core.js"), _about()):
        assert not re.search(r"\bflop|\bbust\b|\bsteals?\b|(good|bad|great|poor) signing", text, re.I)
