import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"

PAGES = {"player": "player.js", "coaches": "coaches.js", "clubs": "clubs.js", "seasons": "seasons.js"}


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("page,script", PAGES.items())
def test_the_page_loads_the_honours_helper_before_its_own_script(page, script):
    html = _read(page + ".html")
    order = ["clubs-core.js", "awards-core.js", "honours.js", script]
    pos = [html.index(f'src="{s}"') for s in order]
    assert pos == sorted(pos)
    assert "Honours.ready.then" in _read(script)


def test_no_page_waits_for_the_honours_before_it_draws():
    for script in PAGES.values():
        assert not re.search(r"await[^;]*Honours", _read(script), re.S), script


def test_honours_never_call_a_vote_wrong():
    for name in ["honours.js", "club-ui.js", *PAGES.values()]:
        assert not re.search(r"snub|should have|robbed|deserved", _read(name), re.I), name
