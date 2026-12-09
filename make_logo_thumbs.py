"""Generate 64x64 RGBA thumbnails of docs/logos/*.png into docs/logos/64/."""
from pathlib import Path

from PIL import Image, UnidentifiedImageError

LOGO_DIR = Path(__file__).resolve().parent / "docs" / "logos"
THUMB_DIR = LOGO_DIR / "64"


def make_thumb(src, dst, size=64):
    """Fit src inside a size x size transparent canvas (aspect preserved, centered)."""
    img = Image.open(src).convert("RGBA")
    img.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, optimize=True)


def main():
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    done = skipped = 0
    for src in sorted(LOGO_DIR.glob("*.png")):
        dst = THUMB_DIR / src.name
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            skipped += 1
            continue
        try:
            make_thumb(src, dst)
        except UnidentifiedImageError:
            print(f"skipped (not a raster image): {src.name}")
            continue
        done += 1
    print(f"thumbnails: {done} written, {skipped} up to date")


if __name__ == "__main__":
    main()
