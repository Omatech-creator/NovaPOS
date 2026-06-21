"""
Generate the NovaPOS application icon (a white shopping cart on a rounded blue
tile) and save it as PNG + multi-size ICO in assets/icons/.

Run once: ``python -m utils.make_icon``  (also invoked on first launch if the
icon is missing). Pure Pillow — no external image assets needed.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from config.settings import ICONS_DIR

ICON_PNG = ICONS_DIR / "app.png"
ICON_ICO = ICONS_DIR / "app.ico"

_BG = (79, 124, 255, 255)        # brand blue  #4F7CFF
_BG2 = (61, 104, 230, 255)       # darker blue for subtle gradient
_FG = (255, 255, 255, 255)


def _rounded_gradient(size: int, radius: int) -> Image.Image:
    """Vertical blue gradient clipped to a rounded square."""
    grad = Image.new("RGBA", (size, size))
    top, bot = _BG, _BG2
    for y in range(size):
        t = y / size
        grad.putpixel  # noqa - placeholder to keep linters calm
    px = grad.load()
    for y in range(size):
        t = y / size
        r = int(top[0] * (1 - t) + bot[0] * t)
        g = int(top[1] * (1 - t) + bot[1] * t)
        b = int(top[2] * (1 - t) + bot[2] * t)
        for x in range(size):
            px[x, y] = (r, g, b, 255)

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1],
                                           radius=radius, fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def _draw_cart(img: Image.Image) -> None:
    """Draw a clean white shopping-cart glyph centred on the tile."""
    s = img.size[0]
    d = ImageDraw.Draw(img)
    lw = max(2, s // 32)                 # stroke width

    # coordinates scaled to a 100x100 design grid
    def p(x, y):
        return (x / 100 * s, y / 100 * s)

    # handle (from rail up-left)
    d.line([p(20, 30), p(30, 30)], fill=_FG, width=lw, joint="curve")
    # basket: top rail then slanted sides forming a trapezoid
    basket = [p(30, 30), p(78, 30), p(70, 56), p(38, 56)]
    d.line(basket + [basket[0]], fill=_FG, width=lw, joint="curve")
    # diagonal from handle to basket bottom-left
    d.line([p(30, 30), p(38, 56)], fill=_FG, width=lw, joint="curve")
    # legs down to wheels
    d.line([p(38, 56), p(40, 66)], fill=_FG, width=lw, joint="curve")
    d.line([p(70, 56), p(68, 66)], fill=_FG, width=lw, joint="curve")
    d.line([p(34, 66), p(72, 66)], fill=_FG, width=lw, joint="curve")
    # wheels
    rw = s * 0.05
    for cx, cy in (p(44, 76), p(66, 76)):
        d.ellipse([cx - rw, cy - rw, cx + rw, cy + rw], fill=_FG)


def generate() -> Path:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    size = 256
    img = _rounded_gradient(size, radius=size // 5)
    _draw_cart(img)
    img.save(ICON_PNG)
    img.save(ICON_ICO, sizes=[(16, 16), (32, 32), (48, 48), (64, 64),
                              (128, 128), (256, 256)])
    return ICON_ICO


def ensure() -> None:
    """Create the icon if it doesn't already exist."""
    if not ICON_ICO.exists() or not ICON_PNG.exists():
        try:
            generate()
        except Exception:
            pass


if __name__ == "__main__":
    print("Icon written to:", generate())
