"""The pages that show a player's or a club's moves (moves.js): script order, and nothing waits for the data."""
import re
from pathlib import Path

import pytest

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

PAGES = {"player": "player.js", "clubs": "clubs.js", "seasons": "seasons.js", "projections": "projections.js"}


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("page,script", PAGES.items())
def test_the_page_loads_the_helper_after_the_wording_and_before_its_own_script(page, script):
    html = _read(page + ".html")
    pos = [html.index(f'src="{s}"') for s in ["transfers-core.js", "moves.js", script]]
    assert pos == sorted(pos)


def test_no_page_waits_for_the_moves_before_it_draws():
    for script in PAGES.values():
        assert "Moves." in _read(script), script
        assert not re.search(r"\bawait\b[^;]*\bMoves\.", _read(script), re.S), script


def test_the_wording_of_a_move_is_written_once():
    text = _read("moves.js")
    assert "fromText" in text and "toText" in text
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert "not known" not in re.sub(r"(previous|next) club not known|Not known whether[^'\"]*", "", code)


def test_moves_never_call_a_signing_good_or_bad():
    assert not re.search(r"\b(good|bad|best|worst|flop|bargain) (signing|move)", _read("moves.js"), re.I)


def test_claude_md_names_the_page_the_data_and_the_scripts():
    text = project_docs.read_all()
    for needle in ["transfers.html", "docs/data/transfers/", "data_cache/transfers/", "fetch_transfers.py", "build_transfers.py", "moves.js"]:
        assert needle in text, needle
