"""The notes for whoever works on the code: CLAUDE.md and the reference files it points to."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "superpowers" / "reference"


def read_all():
    return "\n".join(p.read_text(encoding="utf-8") for p in [ROOT / "CLAUDE.md", *sorted(REFERENCE.glob("*.md"))])
