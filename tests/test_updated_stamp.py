"""One shared 'last updated' line: every data page loads updated-stamp.js."""
import glob
import json
import os
import re

import export_dashboard_data as ex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')


def _pages():
    return [p for p in sorted(glob.glob(os.path.join(DOCS, '*.html')))
            if os.path.basename(p) != 'about.html']


def test_every_page_has_stamp_in_header_and_script():
    assert _pages()
    for p in _pages():
        html = open(p, encoding='utf-8').read()
        m = re.search(r'<header class="page-head">(.*?)</header>', html, re.S)
        assert m, p
        assert 'id="last-updated"' in m.group(1), p
        assert '<script src="updated-stamp.js"></script>' in html, p


def test_no_other_script_writes_the_stamp():
    for p in glob.glob(os.path.join(DOCS, '*.js')) + glob.glob(os.path.join(DOCS, '*.html')):
        if os.path.basename(p) == 'updated-stamp.js':
            continue
        text = open(p, encoding='utf-8').read()
        if p.endswith('.html'):
            text = ''.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', text, re.S))
        assert "'last-updated'" not in text and '"last-updated"' not in text, p


def test_write_updated_json(tmp_path):
    out = tmp_path / 'updated.json'
    ex.write_updated_json(str(out), '2026-12-11T16:14:07Z', 16, 2026)
    assert json.loads(out.read_text(encoding='utf-8')) == {
        'updated': '2026-12-11T16:14:07Z', 'round': 16, 'season': 2026}
