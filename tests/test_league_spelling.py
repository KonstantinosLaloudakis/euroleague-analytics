"""The site spells the competition the official way: "EuroLeague"."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = 'Euro' + 'league'


def test_site_and_scripts_use_the_official_spelling():
    files = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '--', 'docs/*.html', 'docs/*.js', '*.py',
                            'README.md', 'docs/data/current/rivalry_notes.json'],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(files) > 100
    bad = [f for f in files if not f.startswith('archive/') and (ROOT / f).exists()
           and OLD in (ROOT / f).read_text(encoding='utf-8', errors='ignore')]
    assert not bad, f'write "EuroLeague" in: {bad}'
