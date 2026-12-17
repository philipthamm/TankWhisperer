"""Regenerate raster assets from the original editable drawings."""

from io import BytesIO
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "branding"
STATIC = ROOT / "tankwhisperer/static"
HARDWARE = ROOT / "docs/hardware"


def render(path, size=None):
    options = {} if size is None else {"output_width": size, "output_height": size}
    return cairosvg.svg2png(url=str(path), **options)


def main():
    master = BRAND / "icon.svg"
    (STATIC / "favicon.svg").write_bytes(master.read_bytes())
    for directory, name, size in [
        (STATIC, "apple-touch-icon.png", 180),
        (BRAND, "icon-192.png", 192),
        (BRAND, "icon-512.png", 512),
    ]:
        (directory / name).write_bytes(render(master, size))
    icons = [Image.open(BytesIO(render(master, size))) for size in (48, 32, 16)]
    icons[0].save(
        STATIC / "favicon.ico",
        sizes=[(48, 48), (32, 32), (16, 16)],
        append_images=icons[1:],
    )
    (BRAND / "social-preview.png").write_bytes(render(BRAND / "banner.svg"))
    for drawing in HARDWARE.glob("*.svg"):
        drawing.with_suffix(".png").write_bytes(render(drawing))


if __name__ == "__main__":
    main()
