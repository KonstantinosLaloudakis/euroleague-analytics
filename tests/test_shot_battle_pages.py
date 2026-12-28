import json
from pathlib import Path

from tests import project_docs

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def _read(p):
    return (DOCS / p).read_text(encoding="utf-8")


def test_replay_and_recap_load_shot_battle_before_page_script():
    for page, script in (("replay.html", "app.js"), ("recap.html", "recap.js")):
        html = _read(page)
        assert html.index('src="shot-battle.js"') < html.index(f'src="{script}"')


def test_about_documents_shot_battle_with_fitted_constants():
    about = _read("about.html")
    section = about[about.index('id="shot-quality"'):]
    consts = json.loads(_read("data/shots/index.json"))["constants"]
    assert "expected standings" in section.lower()
    assert "steal" in section.lower()
    assert f"{consts['win_b']:.3f}" in section
    assert f"{consts['win_a']:.3f}" in section


def test_claude_md_mentions_games_files():
    md = project_docs.read_all()
    assert "docs/data/shots/games/" in md
    assert "win_b" in md
