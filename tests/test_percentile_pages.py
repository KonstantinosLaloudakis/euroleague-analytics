"""Static checks: Careers and Compare load the percentile card and use it."""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _srcs(html):
    return re.findall(r'<script[^>]+src="([^"?]+)', html)


def _check(page, script):
    s = _srcs((DOCS / page).read_text(encoding="utf-8"))
    for name in ("constants.js", "team-logos.js", "heat-shade.js", "percentile-card.js"):
        assert name in s, (page, name)
        assert s.index(name) < s.index(script), (page, name)
    assert s.index("constants.js") < s.index("team-logos.js")
    assert s.index("heat-shade.js") < s.index("percentile-card.js")
    assert "share-card.js" in s, page
    assert s.index("share-card.js") < s.index("percentile-card.js")
    assert "PercentileCard" in (DOCS / script).read_text(encoding="utf-8")


def test_careers_loads_percentile_card():
    _check("player.html", "player.js")
    assert 'id="pct-card"' in (DOCS / "player.js").read_text(encoding="utf-8")


def test_compare_loads_percentile_card():
    _check("compare.html", "compare.js")


def test_the_pages_wait_for_the_percentile_file():
    """A file that cannot be made reaches their `catch`, and no rejection is left unhandled."""
    for script in ("player.js", "compare.js"):
        js = (DOCS / script).read_text(encoding="utf-8")
        assert "await PercentileCard.download(" in js, script
