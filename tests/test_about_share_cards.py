"""About: the pictures of a career and of the findings of the three story pages (share-card.js)."""
import re
from pathlib import Path

ABOUT = (Path(__file__).resolve().parents[1] / 'docs' / 'about.html').read_text(encoding='utf-8')


def text():
    """The words under "Images to share", which follows "Percentile cards"."""
    assert ABOUT.index('>Percentile cards</h4>') < ABOUT.index('>Images to share</h4>')
    part = ABOUT.split('>Images to share</h4>')[1].split('<h4')[0]
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', part).replace('&rsquo;', "'").replace('&ldquo;', '"')
                  .replace('&rdquo;', '"'))


def test_it_names_the_pages_and_the_button():
    said = text()
    for name in ('Careers', 'How the Game Changed', 'How Players Age', 'Home Court', 'Download image'):
        assert name in said, name


def test_a_picture_carries_its_source_and_the_day_of_the_data():
    said = text()
    assert 'source' in said and 'euroleague.net' in said and 'FIBA' in said
    assert 'the day the data was last updated' in said


def test_nothing_is_uploaded():
    assert 'nothing is uploaded' in text().lower()
