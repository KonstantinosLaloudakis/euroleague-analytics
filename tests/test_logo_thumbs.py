import re
from pathlib import Path

from PIL import Image

import make_logo_thumbs

ROOT = Path(__file__).resolve().parent.parent


def test_make_thumb_fits_and_centers(tmp_path):
    src = tmp_path / "src.png"
    dst = tmp_path / "dst.png"
    Image.new("RGBA", (200, 100), (255, 0, 0, 255)).save(src)
    make_logo_thumbs.make_thumb(str(src), str(dst))
    img = Image.open(dst)
    assert img.size == (64, 64)
    assert img.mode == "RGBA"
    assert img.getpixel((32, 32)) == (255, 0, 0, 255)
    assert img.getpixel((32, 2))[3] == 0


def test_every_team_has_a_thumbnail():
    js = (ROOT / "docs" / "constants.js").read_text(encoding="utf-8")
    block = js.split("const TEAM_NAMES", 1)[1].split("};", 1)[0]
    codes = re.findall(r"([A-Z]{3})\s*:", block)
    assert codes
    for code in codes:
        if code in ("UKS", "IRA", "LEV", "LUL", "RAA",    # no logo: team-logos.js shows the code
                    "ANB", "DHE", "GKI", "PBR", "FCP", "SMR"):
            continue
        p = ROOT / "docs" / "logos" / "64" / f"{code}.png"
        assert p.exists(), code
        assert Image.open(p).size == (64, 64), code
