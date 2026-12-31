"""A shared link shows a picture: every page names one by its full address (LinkedIn and others read no relative ones)."""
import glob
import os
import re

import pytest

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs')
SITE = 'https://konstantinoslaloudakis.github.io/euroleague-analytics/'
PAGES = sorted(glob.glob(os.path.join(DOCS, '*.html')))


def tag(html, name):
    found = re.findall(r'<meta (?:property|name)="' + name + r'"\s+content="([^"]*)"', html)
    assert len(found) == 1, f'{name}: {len(found)} times'
    return found[0]


@pytest.mark.parametrize('path', PAGES, ids=os.path.basename)
def test_a_link_to_the_page_has_a_preview(path):
    html = open(path, encoding='utf-8').read()
    for name in ('og:title', 'og:description'):
        assert tag(html, name).strip()
    assert tag(html, 'og:type') == 'website'
    assert tag(html, 'twitter:card') == 'summary_large_image'
    picture = tag(html, 'og:image')
    assert picture.startswith(SITE)
    assert os.path.isfile(os.path.join(DOCS, picture[len(SITE):]))
