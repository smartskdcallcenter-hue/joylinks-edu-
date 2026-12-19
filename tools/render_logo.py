"""Render Joylinks Edu logo PNG exports from the same geometry as logo-mark.svg.

Outputs (static/img/):
  logo-1024.png, logo-512.png, logo-192.png, logo-64.png, logo-32.png  (rounded, transparent corners)
  logo-avatar-512.png                                                   (full-bleed square, for Telegram bot photo)
Also writes static/favicon.ico (16/32/48).
"""
from PIL import Image, ImageDraw
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "img"
OUT.mkdir(parents=True, exist_ok=True)

STOPS = [(0.0, (0x6D, 0x5E, 0xFC)), (0.55, (0x4F, 0x46, 0xE5)), (1.0, (0x0E, 0xA5, 0xE9))]


def color_at(t):
    t = max(0.0, min(1.0, t))
    for i in range(len(STOPS) - 1):
        t0, c0 = STOPS[i]
        t1, c1 = STOPS[i + 1]
        if t <= t1 or i == len(STOPS) - 2:
            u = (t - t0) / (t1 - t0)
            return tuple(round(c0[k] + (c1[k] - c0[k]) * u) for k in range(3))
    return STOPS[-1][1]


def gradient(n):
    lut = [color_at(s / (2 * (n - 1))) for s in range(2 * n - 1)]
    img = Image.new("RGB", (n, n))
    px = img.load()
    for y in range(n):
        row = lut[y:y + n]
        for x in range(n):
            px[x, y] = row[x]
    return img


def rounded_mask(n, ss=4):
    m = Image.new("L", (n * ss, n * ss), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, n * ss - 1, n * ss - 1], radius=round(18 / 64 * n * ss), fill=255)
    return m.resize((n, n), Image.LANCZOS)


def e_layer(n, ss=4):
    m = Image.new("L", (n * ss, n * ss), 0)
    d = ImageDraw.Draw(m)
    s = n * ss / 64
    w = 7 * s
    r = w / 2
    P = lambda x, y: (x * s, y * s)
    d.line([P(42, 17), P(25, 17), P(25, 47), P(38, 47), P(46, 38)],
           fill=255, width=round(w), joint="curve")
    d.line([P(25, 32), P(36.5, 32)], fill=255, width=round(w), joint="curve")
    for cx, cy in [P(42, 17), P(46, 38), P(36.5, 32), P(25, 32)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m.resize((n, n), Image.LANCZOS)


def render(n, avatar=False):
    img = gradient(n)
    white = Image.new("RGB", (n, n), (255, 255, 255))
    img.paste(white, mask=e_layer(n))
    if avatar:
        img.putalpha(255)
    else:
        img.putalpha(rounded_mask(n))
    return img


def main():
    for n in (1024, 512, 192, 64, 32):
        render(n).save(OUT / f"logo-{n}.png", optimize=True)
        print("logo-%d.png" % n)
    render(512, avatar=True).save(OUT / "logo-avatar-512.png", optimize=True)
    print("logo-avatar-512.png")

    fav = Image.open(OUT / "logo-64.png")
    fav.save(ROOT / "static" / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("favicon.ico")


if __name__ == "__main__":
    main()
