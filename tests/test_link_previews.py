"""A shared link shows a picture: every page names one by its full address (LinkedIn and others read no relative ones)."""
import glob
import os
import re

import pytest
from PIL import Image

from make_previews import STORIES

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


@pytest.mark.parametrize('path', PAGES, ids=os.path.basename)
def test_the_page_gives_its_pictures_size_and_says_what_it_shows(path):
    html = open(path, encoding='utf-8').read()
    with Image.open(os.path.join(DOCS, tag(html, 'og:image')[len(SITE):])) as picture:
        size = picture.size
    assert (int(tag(html, 'og:image:width')), int(tag(html, 'og:image:height'))) == size
    alt = tag(html, 'og:image:alt')
    assert alt.strip()
    assert not re.search(r'\d', alt), 'the figures change every season, the tag does not'


@pytest.mark.parametrize('path', PAGES, ids=os.path.basename)
def test_a_story_page_has_its_own_picture_and_the_others_share_one(path):
    html = open(path, encoding='utf-8').read()
    name = os.path.splitext(os.path.basename(path))[0]
    expected = f'previews/{name}.png' if name in STORIES else 'og-image.png'
    assert tag(html, 'og:image') == SITE + expected


def test_every_picture_has_a_page_that_names_it():
    named = {tag(open(path, encoding='utf-8').read(), 'og:image') for path in PAGES}
    pictures = os.listdir(os.path.join(DOCS, 'previews'))
    assert [p for p in pictures if f'{SITE}previews/{p}' not in named] == []
