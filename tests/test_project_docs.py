"""CLAUDE.md is read in every session, so it stays short and points to the reference files."""
import re

from tests.project_docs import REFERENCE, ROOT, read_all

CLAUDE = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_claude_md_stays_short():
    assert len(CLAUDE) < 12_000, "move the details to superpowers/reference/"


def test_the_table_lists_every_reference_file():
    assert set(re.findall(r"^\| `([a-z-]+\.md)` \|", CLAUDE, re.M)) == {p.name for p in REFERENCE.glob("*.md")}


def test_every_builder_of_the_pipeline_has_its_notes():
    steps = set(re.findall(r"'(build_\w+\.py)'", (ROOT / "refresh_all.py").read_text(encoding="utf-8")))
    docs = read_all()
    assert len(steps) > 25 and sorted(s for s in steps if s not in docs) == []


def test_every_page_is_listed():
    frontend = (REFERENCE / "frontend.md").read_text(encoding="utf-8")
    pages = {p.name for p in (ROOT / "docs").glob("*.html")} - {"404.html"}
    assert sorted(p for p in pages if p not in frontend) == []
