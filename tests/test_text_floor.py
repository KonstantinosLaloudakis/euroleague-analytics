"""No visible text under 11px: CSS, inline styles, JS template strings, SVG font-size attributes.

Plotly layout `font: { size: N }` objects are not matched (they are not font-size declarations)
and are out of scope.
"""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
FLOOR_PX = 11.0
ROOT_PX = 16.0

# (file name, value) pairs allowed under the floor, with a reason.
ALLOW = {}

DECL = re.compile(r"font-size\s*:\s*(\d*\.?\d+)\s*(px|rem|em)\b")
ATTR = re.compile(r"font-size\s*=\s*[\"'](\d*\.?\d+)(px)?[\"']")


def _px(value, unit):
    v = float(value)
    return v if unit in ("px", None) else v * ROOT_PX


def _offenders():
    files = list(DOCS.glob("*.html")) + list(DOCS.glob("*.css")) + list(DOCS.glob("*.js"))
    found = []
    for f in sorted(files):
        text = f.read_text(encoding="utf-8")
        for n, line in enumerate(text.splitlines(), 1):
            for rx in (DECL, ATTR):
                for m in rx.finditer(line):
                    unit = m.group(2) if rx is DECL else "px"
                    px = _px(m.group(1), unit)
                    if px < FLOOR_PX and (f.name, m.group(0)) not in ALLOW:
                        found.append(f"{f.name}:{n}: {m.group(0)}")
    return found


def test_root_font_size_is_16px():
    css = (DOCS / "style.css").read_text(encoding="utf-8")
    assert not re.search(r"html\s*\{[^}]*font-size", css), "root font-size changed; update ROOT_PX"


def test_no_font_size_under_11px():
    found = _offenders()
    assert not found, "font-size under 11px:\n" + "\n".join(found)
