"""Coaching decisions: the card on the Coaches page, its data and About."""
import json
import re
from pathlib import Path

import pytest

import coach_decisions

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


def _data():
    return json.loads(_read("data/coach_decisions.json"))


def test_the_page_loads_the_core_first_and_reads_the_file():
    html = _read("coaches.html")
    assert html.index('src="coaches-core.js"') < html.index('src="coach-decisions-core.js"') < html.index('src="coaches.js"')
    assert "data/coach_decisions.json" in _read("coaches.js")


def test_new_styles_have_no_green_or_red_and_no_small_text():
    css = "\n".join(line for line in _read("coaches.html").splitlines() if re.search(r"co-dec|co-chip|co-text", line))
    block = _read("coaches.html").split("#co-decisions {")[1].split("@media")[0]
    assert not re.search(r"green|red\b", css + block)
    assert all(int(px) >= 12 for px in re.findall(r"font-size: (\d+)px", block))


def test_the_words_never_judge():
    text = _read("coach-decisions-core.js") + _read("coaches.js").split("Coaching decisions ──")[1].split("function showList")[0]
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S).lower().replace("good looks", "")     # the spec's own words about shots
    for word in (r"\bgood\b", r"\bbad\b", r"\bsmart\b", r"mistake", r"\bshould\b", r"\bwill\b", r"proven"):
        assert not re.search(word, text), word


# ── About ──
# About states its period. Once a later season is finished it still reads true, and the figures are not checked until
# they are updated.


def _raw():
    return _read("about.html").split('<div class="about-section" id="coaching-decisions">')[1].split('<p class="about-back">')[0]


def about_section():
    text = re.sub(r"<[^>]+>", " ", _raw()).replace("&rsquo;", "’").replace("&ndash;", "–").replace("&plusmn;", "±").replace("&mdash;", "—")
    return " ".join(text.split())


def test_about_has_the_entry_after_coaches_and_both_link():
    about = _read("about.html")
    toc = re.search(r'<nav class="about-toc".*?</nav>', about, re.S).group(0)
    assert re.search(r'href="#coaches">[^<]*</a></li>\s*<li><a href="#coaching-decisions">Coaching Decisions</a>', toc)
    sections = re.findall(r'<div class="about-section" id="([^"]+)"', about)
    assert sections[sections.index("coaches") + 1] == "coaching-decisions"
    coaches = about.split('<div class="about-section" id="coaches">')[1].split('<p class="about-back">')[0]
    assert 'href="#coaching-decisions"' in coaches
    assert 'href="#beyond-chance"' in _raw() and 'href="coaches.html#co-decisions"' in _raw()


def test_about_says_the_rules_who_is_listed_and_what_is_not_seen():
    text = about_section().lower()
    assert f"{coach_decisions.MIN_CASES} or more cases" in text
    for said in ("second foul", "within 60 seconds", "32 to 43 seconds", "28 or more", "4 to 24 seconds",
                 "injur", "tired", "who comes on", "why", "not proof", "third", "challenge", "2011-12"):
        assert said in text, said
    for word in (" will ", " should ", "proven", "mistake", "smart"):
        assert word not in text, word


def test_about_describes_the_resting_comparison_and_the_fouls():
    text = about_section()
    assert "is taken from the cases themselves" in text
    assert "The foul may not have been deliberate, and technical fouls and fouls by the bench do not count." in text
    assert "From a minute after the foul to half-time the difference was" in text


def test_about_quotes_the_built_figures():
    text = about_section()
    last = int(re.search(r"2011-12 to (\d{4})-\d\d", text).group(1))
    check = _data()["check"]
    if check["to"] != last:
        assert check["to"] > last
        pytest.skip(f"a later season than {last} is finished; About still names its period")
    early, two, three = check["early"], check["two"], check["three"]
    pct = lambda x: f"{int(100 * x + 0.5)}%"
    assert f"{early['n']:,} cases" in text and f"{pct(early['share'])} of the time" in text and f"{pct(early['one'])} after a first foul" in text
    assert f"{check['listed']} coaches were listed and {check['marked']} of them marked" in text
    assert f"{check['more']} for taking the starter off more often and {check['fewer']} for less often" in text
    r, n = check["repeat"]
    assert f"{r:.2f} ({n} coaches" in text
    assert f"{early['diff']:+.1f} points (give or take {early['pm']:.1f})" in text
    assert f"{pct(early['rested']['out'])} of those taken off and {pct(early['stayed']['out'])} of the others" in text
    assert f"{two['n']:,} chances" in text and f"{pct(two['early'])} of them" in text
    assert f"{two['gain']:+.2f} points (give or take {two['pm']:.2f})" in text
    (n1, w1), (n2, w2) = three["foul"], three["none"]
    assert f"{n1} cases with a foul, the leader won {pct(w1 / n1)}" in text
    assert f"{n2} without one, {pct(w2 / n2)}" in text
