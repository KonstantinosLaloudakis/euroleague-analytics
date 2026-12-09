"""Every page shows team logos through the shared TeamLogos helper."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_no_hand_made_team_badges():
    offenders = []
    for p in list(DOCS.glob("*.js")) + list(DOCS.glob("*.html")):
        if p.name == "team-logos.js":
            continue
        if re.search(r'class="[^"]*\bteam-badge\b', p.read_text(encoding="utf-8")):
            offenders.append(p.name)
    assert not offenders, offenders


def test_pages_load_team_logos():
    problems = []
    for page in DOCS.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        srcs = re.findall(r'<script[^>]+src="([^"?]+)', html)
        uses = any(
            s.endswith(".js") and (DOCS / s).exists()
            and "TeamLogos." in (DOCS / s).read_text(encoding="utf-8")
            for s in srcs if s != "team-logos.js"
        ) or "TeamLogos." in re.sub(r'<script[^>]+src=[^>]*></script>', '', html)
        if not uses:
            continue
        if "team-logos.js" not in srcs or "constants.js" not in srcs:
            problems.append(page.name)
        elif srcs.index("team-logos.js") < srcs.index("constants.js"):
            problems.append(page.name + " order")
    assert not problems, problems


def test_logo_text_is_neutral():
    recap = _read("recap.js")
    m = re.search(r'game-card-code[^\n]*', recap)
    assert m and "teamInk(" not in m.group(0)
    assert "teamInk(" not in "".join(re.findall(r'h2h-team-title[^\n]*', _read("h2h.js")))
    assert "teamInk(" not in "".join(re.findall(r'team-chip-code[^\n]*', _read("team.js")))
    assert "teamInk(" not in "".join(re.findall(r'team-chip-name[^\n]*', _read("network.js")))
