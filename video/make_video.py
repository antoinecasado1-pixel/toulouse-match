#!/usr/bin/env python3
"""Docu "paper Vox" façon After Effects (1:30, sans voix off) sur Thomas Jørgensen (Toulouse FC).

Style "papier découpé" : feuilles texturées, bords déchirés, photos scotchées avec ombre portée,
marqueur irrégulier, tremblement stop-motion (15 i/s), typo massive et graphiques Vox.
Filtres photo (trame de points, bichromie, noir et blanc -> couleur), 6 transitions, flashs, confettis, glitch.

Rendu 100 % code : Pillow + numpy pour l'image, ffmpeg pour l'assemblage.
Les photos sont lues dans video/photos/ (1.png 2.webp 3.png 4.webp 5.png), ou PHOTOS_DIR.

Usage :
    python3 video/make_video.py            # rend video/jorgensen_docu.mp4
    python3 video/make_video.py --stills   # images PNG de contrôle dans video/stills/
"""
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS, DUR = 1920, 1080, 30, 90
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_MP4 = os.path.join(OUT_DIR, "jorgensen_docu.mp4")
PHOTOS = os.environ.get("PHOTOS_DIR", os.path.join(OUT_DIR, "photos"))
PHOTO_FILES = {1: "1.png", 2: "2.webp", 3: "3.png", 4: "4.webp", 5: "5.png"}

# ---------------------------------------------------------------- palette
VIOLET = (84, 38, 140)
VIOLET_D = (64, 26, 108)
LAV = (206, 188, 240)
YELLOW = (255, 226, 0)
INK = (18, 18, 24)
WHITE = (255, 255, 255)
GREY = (150, 150, 160)
DK_RED = (200, 16, 46)
BLACK = (0, 0, 0)

# ---------------------------------------------------------------- polices
_FD = "/usr/share/fonts/opentype/inter/"
_fc = {}


def F(weight, size):
    key = (weight, size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(f"{_FD}Inter-{weight}.otf", size)
    return _fc[key]


def SERIF(size):
    key = ("serif", size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf", size)
    return _fc[key]


# ---------------------------------------------------------------- maths d'animation
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def P(t, start, dur):
    return clamp((t - start) / dur)


def eo(p):
    return 1 - (1 - p) ** 3


def eio(p):
    return 3 * p * p - 2 * p ** 3


def eob(p):
    c1, c3 = 1.4, 2.4
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def lerp(a, b, p):
    return a + (b - a) * p


# ---------------------------------------------------------------- photos
_ph = {}


def photo(n):
    if n not in _ph:
        _ph[n] = Image.open(os.path.join(PHOTOS, PHOTO_FILES[n])).convert("RGB")
    return _ph[n]


def kb(n, p, z0=1.0, z1=1.12, c0=(0.5, 0.5), c1=(0.5, 0.5), size=(W, H)):
    """Plan "Ken Burns" : recadrage progressif d'une photo, ajusté en 'cover'."""
    src = photo(n)
    sw, sh = src.size
    tw_, th_ = size
    asp = tw_ / th_
    if sw / sh > asp:
        bh, bw = sh, sh * asp
    else:
        bw, bh = sw, sw / asp
    z = lerp(z0, z1, p)
    cw, ch = bw / z, bh / z
    cx, cy = lerp(c0[0], c1[0], p) * sw, lerp(c0[1], c1[1], p) * sh
    x0 = clamp(cx - cw / 2, 0, sw - cw)
    y0 = clamp(cy - ch / 2, 0, sh - ch)
    return src.resize(size, Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


_vig = {}


def vignette(size=(W, H), strength=0.62):
    key = (size, strength)
    if key not in _vig:
        w, h = size
        xs = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
        ys = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
        r2 = np.clip((xs ** 2 * 0.8 + ys ** 2 * 1.1) / 1.5, 0, 1)
        v = 1 - strength * r2 ** 1.3
        _vig[key] = Image.fromarray((v * 255).astype(np.uint8), "L").convert("RGB")
    return _vig[key]


def grade(im, amount=1.0):
    v = vignette(im.size)
    if amount < 1:
        v = Image.blend(Image.new("RGB", im.size, WHITE), v, amount)
    return ImageChops.multiply(im, v)


_grain = []


def grain(im, i, s=6.0):
    if not _grain:
        rng = np.random.default_rng(7)
        for _ in range(8):
            _grain.append(rng.normal(0, s, (H, W, 1)).astype(np.int16))
    a = np.asarray(im, dtype=np.int16) + _grain[i % 8]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


# ---------------------------------------------------------------- primitives de dessin
def text(im, xy, s, font, fill, p=1.0, align="l", rise=46, lh=None, a=1.0):
    """Texte (multi-ligne possible) qui monte en fondu. Ancre = coin haut."""
    if p <= 0 or a <= 0:
        return
    e = eo(p) * a
    lines = s.split("\n")
    lh = lh or int(font.size * 1.08)
    for i, ln in enumerate(lines):
        w = int(font.getlength(ln))
        x, y = xy
        if align == "m":
            x -= w / 2
        elif align == "r":
            x -= w
        pad = 14
        layer = Image.new("RGBA", (w + 2 * pad, int(font.size * 1.5) + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((pad, pad), ln, font=font, fill=fill + (255,))
        al = layer.getchannel("A").point(lambda v: int(v * e))
        layer.putalpha(al)
        im.paste(layer, (int(x - pad), int(y + i * lh - pad + (1 - eo(p)) * rise)), layer)


def tracked(im, xy, s, font, fill, a=1.0, sp=7, align="l"):
    """Petites capitales espacées (style chapitrage de docu)."""
    if a <= 0:
        return
    w = sum(font.getlength(c) + sp for c in s) - sp
    x, y = xy
    if align == "r":
        x -= w
    elif align == "m":
        x -= w / 2
    layer = Image.new("RGBA", (int(w) + 40, int(font.size * 1.7)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = 20
    for c in s:
        d.text((cx, 10), c, font=font, fill=fill + (int(255 * a),))
        cx += font.getlength(c) + sp
    im.paste(layer, (int(x - 20), int(y - 10)), layer)


def rect(im, box, fill, radius=0):
    d = ImageDraw.Draw(im)
    if radius:
        d.rounded_rectangle(box, radius=radius, fill=fill)
    else:
        d.rectangle(box, fill=fill)



_BOIL = [0]


def jr(a, b, c=0):
    """Pseudo-aléa déterministe dans [-0.5, 0.5)."""
    return (math.sin(a * 12.9898 + b * 78.233 + c * 37.719) * 43758.5453) % 1 - 0.5


def poly_rect(x0, y0, x1, y1, amp=2.0, step=36):
    """Rectangle aux bords irréguliers (papier découpé / déchiré). Le tremblement change à 8 i/s."""
    bo = _BOIL[0] % 3
    pts = []

    def edge(ax, ay, bx, by, sid):
        n = max(1, int(math.hypot(bx - ax, by - ay) / step))
        for k in range(n):
            f = k / n
            x, y = lerp(ax, bx, f), lerp(ay, by, f)
            gx, gy = round(x / step), round(y / step)
            pts.append((x + 2 * amp * jr(gx, gy, bo + sid), y + 2 * amp * jr(gy, gx + 7, bo + sid * 3)))

    edge(x0, y0, x1, y0, 1)
    edge(x1, y0, x1, y1, 2)
    edge(x1, y1, x0, y1, 3)
    edge(x0, y1, x0, y0, 4)
    return pts


def pap(im, box, fill, amp=2.0, shadow=True, step=36):
    """Bande / carte de papier découpé avec ombre portée."""
    x0, y0, x1, y1 = [float(v) for v in box]
    if x1 - x0 < 6 or y1 - y0 < 6:
        return
    pad = 24
    ox, oy = int(x0) - pad, int(y0) - pad
    w, h = int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad
    pts = [(a - ox, b - oy) for a, b in poly_rect(x0, y0, x1, y1, amp, step)]
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).polygon([(a + 4, b + 6) for a, b in pts], fill=120)
        sh = sh.filter(ImageFilter.GaussianBlur(4))
        layer.paste((0, 0, 0, 255), (0, 0, w, h), sh)
    ImageDraw.Draw(layer).polygon(pts, fill=tuple(fill) + (255,))
    im.paste(layer, (ox, oy), layer)


def hl(im, x, y, w, h, p, color=YELLOW):
    """Surligneur / marqueur irrégulier."""
    if p <= 0:
        return
    ww = w * eo(p)
    if ww < 6:
        return
    ImageDraw.Draw(im).polygon(poly_rect(x, y, x + ww, y + h, 3.0, 30), fill=color)


def circle(im, cx, cy, r, fill=None, outline=None, width=0):
    ImageDraw.Draw(im).ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline, width=width)


def flag_dk(im, x, y, s=1.0):
    w, h = int(84 * s), int(60 * s)
    rect(im, (x, y, x + w, y + h), DK_RED)
    rect(im, (x + 24 * s, y, x + 36 * s, y + h), WHITE)
    rect(im, (x, y + 24 * s, x + w, y + 36 * s), WHITE)


_pt = {}


def paper(color):
    """Feuille de papier : taches douces, grain fin, fibres."""
    if color not in _pt:
        rng = np.random.default_rng(sum(color) + 3)
        small = rng.normal(0, 1, (H // 90 + 2, W // 90 + 2)).astype(np.float32)
        low = np.asarray(Image.fromarray(small, "F").resize((W, H), Image.BICUBIC))
        fine = rng.normal(0, 1, (H, W)).astype(np.float32)
        tex = 1 + 0.012 * low + 0.014 * fine
        fib = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(fib)
        for _ in range(1100):
            x, y = rng.uniform(0, W), rng.uniform(0, H)
            a, ln = rng.uniform(0, 6.28), rng.uniform(6, 24)
            d.line((x, y, x + ln * math.cos(a), y + ln * math.sin(a)), fill=int(rng.uniform(25, 70)), width=1)
        fibn = np.asarray(fib, np.float32) / 255
        delta = 38 if sum(color) < 400 else -22
        arr = np.array(color, np.float32)[None, None, :] * tex[:, :, None] + fibn[:, :, None] * delta
        _pt[color] = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    return _pt[color]


_blob = {}


def blob(seed, color, r=470):
    """Grand disque de papier déchiré, avec ombre."""
    key = (seed, color)
    if key not in _blob:
        rng = np.random.default_rng(seed + 11)
        n = 120
        size = 2 * r + 100
        c = size / 2
        rr = r + np.convolve(rng.normal(0, 10, n), np.ones(3) / 3, mode="same")
        pts = [(c + rr[i] * math.cos(a), c + rr[i] * math.sin(a)) for i, a in enumerate(np.linspace(0, 2 * math.pi, n, endpoint=False))]
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        sh = Image.new("L", (size, size), 0)
        ImageDraw.Draw(sh).polygon([(x + 6, y + 10) for x, y in pts], fill=120)
        sh = sh.filter(ImageFilter.GaussianBlur(9))
        layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        layer.paste((0, 0, 0, 255), (0, 0, size, size), sh)
        layer.paste(paper(color).crop((0, 0, size, size)), (0, 0), mask)
        _blob[key] = layer
    return _blob[key]


def bg(color, t=0, dc=None, seed=0):
    im = paper(color).copy()
    if dc is not None:
        q = int(t * 6)  # la forme "respire" en stop-motion
        b = blob(seed, dc)
        cx = 1500 + 60 * math.sin(q * 0.35 + seed)
        cy = 300 + 40 * math.cos(q * 0.28 + seed)
        im.paste(b, (int(cx - b.width / 2), int(cy - b.height / 2)), b)
    return im


def card(im, img, x, y, p, rot=0.0, border=14, jit=True, tape=True):
    """Photo en papier déchiré : bordure irrégulière, ombre douce, scotch, tremblement stop-motion."""
    if p <= 0:
        return
    e = eob(p)
    w, h = img.size
    fw, fh = w + 2 * border, h + 2 * border
    pad = 44
    pts = [(a + pad, b + pad) for a, b in poly_rect(0, 0, fw, fh, 4.0, 26)]
    size = (fw + 2 * pad, fh + 2 * pad)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    sh = Image.new("L", size, 0)
    ImageDraw.Draw(sh).polygon([(a + 8, b + 13) for a, b in pts], fill=135)
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    layer.paste((0, 0, 0, 255), (0, 0, size[0], size[1]), sh)
    ImageDraw.Draw(layer).polygon(pts, fill=(250, 247, 240, 255))
    layer.paste(img, (pad + border, pad + border))
    if tape:
        for (tx, ty, ang) in ((pad + 30, pad + 6, -32), (pad + fw - 30, pad + 6, 32)):
            tp = Image.new("RGBA", (130, 44), (236, 222, 160, 205))
            tp = tp.rotate(ang, expand=True, resample=Image.BICUBIC)
            layer.paste(tp, (int(tx - tp.width / 2), int(ty - tp.height / 2)), tp)
    bo = _BOIL[0] % 3
    seed = int(x + y)
    if jit:
        rot = rot + 1.1 * jr(seed, bo)
    if rot:
        layer = layer.rotate(rot, resample=Image.BICUBIC, expand=True)
    sc = 0.86 + 0.14 * e
    if abs(sc - 1) > 1e-3:
        layer = layer.resize((max(1, int(layer.width * sc)), max(1, int(layer.height * sc))), Image.BICUBIC)
    al = layer.getchannel("A").point(lambda v: int(v * clamp(p * 2.2)))
    layer.putalpha(al)
    dx = 3 * jr(seed, bo, 5) if jit else 0
    dy = 3 * jr(seed, bo, 9) if jit else 0
    cx, cy = x + fw / 2 + dx, y + fh / 2 + dy
    im.paste(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)), layer)


def chapter(im, label, t, color=None, y=46):
    pin, pout = eo(P(t, 0.4, 0.6)), P(t, 4.2, 0.5)
    if pin <= 0 or pout >= 1:
        return
    f = F("Bold", 24)
    w = sum(f.getlength(c) + 6 for c in label) + 48
    off = (1 - pin) * 400 + pout * 400
    x1 = 1830 + off
    dark = color is not None
    pap(im, (x1 - w, y - 16, x1, y + 46), color if dark else (240, 230, 208), amp=2.0)
    tracked(im, (x1 - 24, y + 2), label, f, WHITE if dark else INK, 1.0, 6, "r")



# ---------------------------------------------------------------- filtres & effets
def gray3(img):
    return img.convert("L").convert("RGB")


def duotone(img, dark, light):
    return ImageOps.colorize(ImageOps.autocontrast(img.convert("L"), cutoff=2), dark, light)


def halftone(img, dark, light, cell=9):
    """Trame de points façon impression (typique Vox)."""
    g = img.convert("L")
    w, h = g.size
    small = np.asarray(g.resize((w // cell + 1, h // cell + 1), Image.BILINEAR), np.float32) / 255
    big = np.kron(small, np.ones((cell, cell), np.float32))[:h, :w]
    yy, xx = np.mgrid[0:cell, 0:cell]
    d = np.hypot(xx - (cell - 1) / 2, yy - (cell - 1) / 2) / (cell * 0.72)
    tile = np.tile(d, (h // cell + 1, w // cell + 1))[:h, :w]
    ink = tile < (1 - big) * 1.05
    arr = np.where(ink[:, :, None], np.array(dark, np.uint8), np.array(light, np.uint8))
    return Image.fromarray(arr.astype(np.uint8))


def reveal(img, p, c0=(30, 12, 60), c1=YELLOW, target=None):
    """Photo qui se "développe" : trame de points, puis bichromie, puis couleur."""
    tgt = img if target is None else target
    if p >= 1:
        return tgt
    p = max(0.0, p)
    ht, du = halftone(img, c0, c1), duotone(img, c0, c1)
    if p < 0.5:
        return Image.blend(ht, du, eo(p / 0.5))
    return Image.blend(du, tgt, eo((p - 0.5) / 0.5))


def flash(im, a, color=WHITE):
    return Image.blend(im, Image.new("RGB", im.size, color), clamp(a)) if a > 0 else im


def punch(im, s):
    if s <= 1.0005:
        return im
    cw, ch = W / s, H / s
    x0, y0 = (W - cw) / 2, (H - ch) / 2
    return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


def rgb_split(im, d):
    d = int(d)
    if d <= 0:
        return im
    a = np.asarray(im).copy()
    a[:, :, 0] = np.roll(a[:, :, 0], d, 1)
    a[:, :, 2] = np.roll(a[:, :, 2], -d, 1)
    return Image.fromarray(a)


CONF = [YELLOW, VIOLET, WHITE, (255, 120, 160), (120, 200, 255)]


def confetti(im, t0, t, n, seed, origin, spread=1.0):
    """Éclats de papier coloré."""
    dt = t - t0
    if dt < 0 or dt > 2.6:
        return
    d = ImageDraw.Draw(im)
    for k in range(n):
        ang = -math.pi / 2 + jr(k, seed, 1) * 2.6 * spread
        sp = 500 + 700 * (jr(k, seed, 2) + 0.5)
        x = origin[0] + sp * math.cos(ang) * dt * 0.9
        y = origin[1] + sp * math.sin(ang) * dt * 0.9 + 0.5 * 1400 * dt * dt
        rot = jr(k, seed, 3) * 6 * math.pi * dt + k
        w, h = 16 + 10 * (jr(k, seed, 4) + 0.5), 8 + 6 * (jr(k, seed, 5) + 0.5)
        pts = [(x + cx * math.cos(rot) - cy * math.sin(rot), y + cx * math.sin(rot) + cy * math.cos(rot))
               for cx, cy in ((-w, -h), (w, -h), (w, h), (-w, h))]
        d.polygon(pts, fill=CONF[k % 5])


# ---------------------------------------------------------------- transitions
def tr_diag(a, b, q):
    """Déchirure diagonale avec bande de papier blanc."""
    X = lerp(-500, W + 500, eio(q))
    n = 28
    edge = [(X + (k / n - 0.5) * 380 + 20 * jr(k, int(q * 20)), H * k / n) for k in range(n + 1)]
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(-10, 0)] + edge + [(-10, H)], fill=255)
    out = Image.composite(b, a, m)
    d = ImageDraw.Draw(out)
    d.polygon([(x + 12, y + 8) for x, y in edge] + [(x + 52, y + 8) for x, y in reversed(edge)], fill=(20, 20, 24))
    d.polygon(edge + [(x + 34, y) for x, y in reversed(edge)], fill=(250, 247, 240))
    return out


def tr_iris(a, b, q):
    """Iris en papier déchiré cerclé de jaune."""
    R = lerp(0, 1350, eio(q))
    n = 90
    pts = [(W / 2 + (R + 16 * jr(k, int(q * 30))) * math.cos(2 * math.pi * k / n),
            H / 2 + (R + 16 * jr(k, int(q * 30))) * math.sin(2 * math.pi * k / n)) for k in range(n)]
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    out = Image.composite(b, a, m)
    if 0.02 < q < 0.98:
        ImageDraw.Draw(out).line(pts + [pts[0]], fill=YELLOW, width=30, joint="curve")
        ImageDraw.Draw(out).line(pts + [pts[0]], fill=INK, width=6, joint="curve")
    return out


def tr_strips(a, b, q):
    """Bandes verticales de papier qui se déplient en cascade."""
    n, sw = 8, W // 8
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    caps = []
    for i in range(n):
        s = clamp((q * 1.7 - i * 0.1) / 0.7)
        hh = H * eo(s)
        x = i * sw
        if i % 2 == 0:
            d.rectangle((x, 0, x + sw, hh), fill=255)
            caps.append((x, hh - 16, x + sw, hh, s))
        else:
            d.rectangle((x, H - hh, x + sw, H), fill=255)
            caps.append((x, H - hh, x + sw, H - hh + 16, s))
    out = Image.composite(b, a, m)
    dd = ImageDraw.Draw(out)
    for (x0, y0, x1, y1, s) in caps:
        if 0.02 < s < 0.98:
            dd.rectangle((x0, y0, x1 - 4, y1), fill=YELLOW)
    return out


def tr_slide(a, b, q):
    out = (a if q < 0.5 else b).copy()
    for col, delay in ((INK, 0.0), (YELLOW, 0.07)):
        qq = clamp(q - delay, 0, 1 - delay) / (1 - delay)
        left = -W - 40 + (2 * W + 80) * qq
        pap(out, (left, -30, left + W + 80, H + 30), col, amp=9.0, step=44)
    return out


def tr_zoom(a, b, q):
    """Zoom traversant avec flash blanc."""
    if q < 0.5:
        im = punch(a, 1 + 0.7 * eo(q / 0.5)).filter(ImageFilter.GaussianBlur(12 * q / 0.5))
    else:
        u = (q - 0.5) / 0.5
        im = punch(b, 1 + 0.25 * (1 - eo(u))).filter(ImageFilter.GaussianBlur(12 * (1 - u)))
    return flash(im, 0.9 * math.sin(math.pi * q))


def tr_glitch(a, b, q):
    """Glitch : bandes décalées et canaux RGB séparés."""
    base = a if q < 0.5 else b
    amt = math.sin(math.pi * q)
    arr = np.asarray(base).copy()
    bo = int(q * 30)
    for k in range(10):
        y0 = int((jr(k, bo, 1) + 0.5) * H)
        hh = int((jr(k, bo, 2) + 0.5) * 90) + 10
        dx = int(jr(k, bo, 3) * 1200 * amt)
        arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], dx, axis=1)
    arr[:, :, 0] = np.roll(arr[:, :, 0], int(34 * amt), 1)
    arr[:, :, 2] = np.roll(arr[:, :, 2], -int(34 * amt), 1)
    return Image.fromarray(arr)


TRANS = {1: tr_diag, 2: tr_iris, 3: tr_strips, 4: tr_slide, 5: tr_zoom, 6: tr_glitch}
TR_HALF = 0.35


# ---------------------------------------------------------------- scènes
SC = [(0, 10), (10, 22), (22, 34), (34, 43), (43, 57), (57, 75), (75, 90)]


def sA(t):
    """Ouverture : photo-papier scotchée sur feuille violette, phrases-chocs, carton titre."""
    im = bg(VIOLET, t, VIOLET_D, 0)
    card(im, reveal(kb(4, eio(P(t, 0, 10)), 1.0, 1.14, (0.55, 0.5), (0.55, 0.45), size=(860, 523)), P(t, 0.5, 1.6)), 1040, 250, P(t, 0.3, 0.8), 2.5)
    lines = [("20 ANS.", 1.7, 3.2), ("DANOIS.", 3.2, 4.7), ("RECORD\nDU CLUB.", 4.7, 6.2)]
    for s_, a0, a1 in lines:
        pin, pout = P(t, a0, 0.5), P(t, a1 - 0.35, 0.35)
        text(im, (110, 380), s_, F("Black", 150), WHITE, pin, a=1 - pout, lh=150)
    if t > 6.2:
        tracked(im, (118, 330), "TOULOUSE MATCH PRÉSENTE", F("Medium", 28), YELLOW, eo(P(t, 6.2, 0.6)), 8)
        text(im, (110, 390), "THOMAS", F("Black", 140), WHITE, P(t, 6.5, 0.7))
        text(im, (110, 530), "JØRGENSEN", F("Black", 140), WHITE, P(t, 6.9, 0.7))
        hl(im, 108, 706, 895, 18, P(t, 7.6, 0.7))
        tracked(im, (118, 770), "MILIEU  ·  DANEMARK  ·  TOULOUSE FC", F("Medium", 26), LAV, eo(P(t, 8.2, 0.6)), 7)
    if 6.5 <= t < 6.8:
        u = 1 - (t - 6.5) / 0.3
        im = rgb_split(flash(im, 0.35 * u), 16 * u)
    return im, 0


def sB(t):
    """Le record : photo de la présentation + chiffres."""
    im = bg((243, 238, 226), t, (232, 224, 206), 1)
    chapter(im, "I · LE RECORD", t, INK)
    text(im, (100, 60), "UN RECORD.", F("Black", 130), INK, P(t, 0.1, 0.6))
    card(im, reveal(kb(1, P(t, 0, 12), 1.0, 1.06, (0.5, 0.5), (0.5, 0.45), size=(820, 460)), P(t, 0.7, 1.5)), 100, 250, P(t, 0.5, 0.7), -2.5)
    text(im, (112, 800), "La présentation officielle au club", F("Medium", 30), (110, 100, 130), P(t, 1.6, 0.6), rise=10)
    x0, sc = 1070, 70
    hl(im, 1052, 236, F("Black", 88).getlength("19 AOÛT 2026") + 28, 96, P(t, 1.0, 0.6))
    text(im, (1064, 230), "19 AOÛT 2026", F("Black", 88), INK, P(t, 0.9, 0.6))
    text(im, (1068, 336), "Contrat de 4 ans · jusqu'en 2030", F("SemiBold", 38), INK, P(t, 1.5, 0.6))
    for v in (0, 5, 10):
        x = x0 + v * sc
        rect(im, (x - 1, 450, x + 1, 760), (205, 195, 175))
        text(im, (x, 770), f"{v} M€", F("Medium", 26), (110, 100, 130), P(t, 2.4, 0.5), "m", rise=0)
    text(im, (x0 + 16, 456), "Première offre (refusée)", F("SemiBold", 34), INK, P(t, 2.6, 0.5), rise=14)
    text(im, (1820, 452), "6 M€", F("Black", 44), INK, P(t, 4.2, 0.4), "r", rise=0)
    p1 = eo(P(t, 3.0, 1.2))
    pap(im, (x0, 505, x0 + 6 * sc * p1, 565), (170, 150, 205))
    text(im, (x0 + 16, 610), "Transfert signé", F("SemiBold", 34), INK, P(t, 5.0, 0.5), rise=14)
    text(im, (1820, 606), "7,5–9 M€", F("Black", 44), VIOLET, P(t, 6.6, 0.4), "r", rise=0)
    end = 9 * eo(P(t, 5.4, 1.4))
    pap(im, (x0, 660, x0 + min(end, 7.5) * sc, 720), VIOLET)
    if end > 7.5:
        pap(im, (x0 + 7.5 * sc, 660, x0 + end * sc, 720), (160, 120, 205), shadow=False)
    text(im, (1820, 985), "Flashscore · Maxifoot · Wikipedia — bonus compris, montant selon les sources",
         F("Medium", 24), (110, 100, 130), P(t, 7.0, 0.6), "r", rise=0)
    confetti(im, 6.6, t, 80, 1, (1700, 960))
    if 6.6 <= t < 6.95:
        im = flash(im, 0.3 * (1 - (t - 6.6) / 0.35), YELLOW)
    return im, 0


def sC(t):
    """Le parcours : portrait + frise."""
    im = bg(INK, t, (28, 28, 38), 2)
    chapter(im, "II · LE PARCOURS", t)
    text(im, (100, 60), "LE PARCOURS", F("Black", 110), YELLOW, P(t, 0.1, 0.6))
    text(im, (104, 190), "Du Danemark à la Haute-Garonne", F("Medium", 44), (200, 200, 212), P(t, 0.6, 0.6))
    card(im, reveal(kb(3, P(t, 0, 12), 1.0, 1.1, (0.45, 0.4), (0.45, 0.36), size=(620, 420)), P(t, 0.7, 1.5), (20, 10, 40), (255, 226, 0)), 1180, 130, P(t, 0.5, 0.7), 2.0)
    f = F("Black", 88)
    text(im, (100, 330), "À 20 ans,", f, WHITE, P(t, 3.6, 0.5))
    text(im, (100, 428), "il rejoint", f, WHITE, P(t, 4.0, 0.5))
    hl(im, 92, 538, f.getlength("la Ligue 1.") + 24, 100, P(t, 4.9, 0.5))
    text(im, (100, 530), "la Ligue 1.", f, INK if t > 5.3 else WHITE, P(t, 4.4, 0.5))
    xs = [170, 565, 960, 1355, 1750]
    tn = [1.4, 3.6, 5.8, 8.0, 10.0]
    y = 830
    lx = float(np.interp(t, tn, xs)) if t >= tn[0] else xs[0]
    rect(im, (170, y - 5, 1750, y + 5), (60, 60, 74))
    rect(im, (170, y - 5, lx, y + 5), WHITE)
    names = ["Herfølge", "FC Copenhague", "Hvidovre", "Viborg FF", "Toulouse FC"]
    subs = ["Formation", "Formation", "Prêt · 2024", "2024 – 2026", "Août 2026"]
    for i, x in enumerate(xs):
        pp = P(t, tn[i], 0.5)
        if pp <= 0:
            continue
        last = i == 4
        r = (34 if last else 22) * eob(pp)
        if last:
            circle(im, x, y, r + 10, fill=YELLOW)
            circle(im, x, y, r, fill=VIOLET)
        else:
            circle(im, x, y, r, fill=WHITE)
        text(im, (x, y - 118), names[i], F("Black", 42 if not last else 50), YELLOW if last else WHITE, pp, "m")
        text(im, (x, y + 62), subs[i], F("Medium", 34), (190, 190, 205), pp, "m")
    return im, 0


def sD(t):
    im = bg(YELLOW, t, (255, 236, 90), 4)
    chapter(im, "III · LA FILIÈRE DANOISE", t, INK)
    f = F("Black", 124)
    text(im, (100, 100), "POURQUOI TOULOUSE", f, INK, P(t, 0.1, 0.6))
    if P(t, 0.9, 0.6) > 0:
        pap(im, (90, 235, 90 + (f.getlength("EST SI DANOIS ?") + 40) * eo(P(t, 0.9, 0.6)), 375), VIOLET, amp=3.0)
    text(im, (100, 220), "EST SI DANOIS ?", f, WHITE, P(t, 1.3, 0.6))
    cards = [("Jens Berthel\nAskou", "Entraîneur", WHITE), ("Casper\nTengstedt", "Attaquant", WHITE),
             ("Thomas\nJørgensen", "Milieu", VIOLET)]
    cw, gap = 550, 35
    for i, (nm, role, col) in enumerate(cards):
        pp = P(t, 2.0 + 1.2 * i, 0.7)
        if pp <= 0:
            continue
        x = 100 + i * (cw + gap)
        y = 470 + (1 - eob(pp)) * 160
        pap(im, (x, y, x + cw, y + 360), col, amp=3.0)
        flag_dk(im, x + 36, y + 34, 0.9)
        text(im, (x + 36, y + 130), nm, F("Black", 62), WHITE if col == VIOLET else INK, 1.0, rise=0, lh=68)
        text(im, (x + 36, y + 288), role.upper(), F("Bold", 32), YELLOW if col == VIOLET else VIOLET, 1.0, rise=0)
    text(im, (100, 900), "Le TFC mise sur la filière danoise.", F("SemiBold", 58), INK, P(t, 6.0, 0.6))
    text(im, (100, 985), "Ligue1.com : « Toulouse revives the Danish trend »", F("Medium", 30), (100, 90, 0), P(t, 6.6, 0.6), rise=0)
    return im, 0


def sE(t):
    """Les débuts : grande photo-papier + liste."""
    im = bg((243, 238, 226), t, (232, 224, 206), 5)
    chapter(im, "IV · LES DÉBUTS", t, INK)
    raw = kb(2, eio(P(t, 0, 14)), 1.0, 1.2, (0.5, 0.5), (0.44, 0.5), size=(900, 600))
    stage = reveal(raw, P(t, 0.5, 1.4), (20, 10, 40), YELLOW, target=gray3(raw))
    col = P(t, 2.6, 0.6)
    card(im, Image.blend(stage, raw, col) if col > 0 else stage, 940, 215, P(t, 0.4, 0.8), -1.5)
    f = F("Black", 92)
    text(im, (100, 150), "LYON 2–0", f, INK, P(t, 1.2, 0.6))
    text(im, (100, 246), "TOULOUSE", f, INK, P(t, 1.5, 0.6))
    text(im, (104, 370), "Une défaite. Mais pas pour lui.", F("SemiBold", 40), VIOLET, P(t, 2.6, 0.6))
    items = ["Débuts salués par\nla presse française", "Félicité par son entraîneur,\nJens Berthel Askou",
             "Décrit comme le meilleur\njoueur offensif du TFC"]
    for i, s_ in enumerate(items):
        pp = P(t, 3.8 + 1.9 * i, 0.6)
        if pp <= 0:
            continue
        yy = 480 + i * 130
        pap(im, (100, yy + 6, 100 + 38 * eob(pp), yy + 44), VIOLET, amp=1.5)
        text(im, (160, yy), s_, F("ExtraBold", 36), INK, pp, rise=24, lh=46)
    if t > 10.0:
        pap(im, (100, 880, 100 + (F("Black", 54).getlength("Un début remarqué.") + 60) * eo(P(t, 10.0, 0.5)), 960), YELLOW, amp=3.0)
        text(im, (130, 888), "Un début remarqué.", F("Black", 54), INK, P(t, 10.3, 0.4), rise=0)
    text(im, (1820, 985), "Flashscore · Maxifoot", F("Medium", 26), GREY, P(t, 6.0, 0.6), "r", rise=0)
    if 2.6 <= t < 3.0:
        im = flash(im, 0.4 * (1 - (t - 2.6) / 0.4), YELLOW)
    return im, 0


EVENTS = [
    (49, "Tengstedt 49' (pen.)", 0, (1, 0)),
    (51, "Tengstedt 51'", 0, (2, 0)),
    (71, "Maja 71'", 1, (2, 1)),
    (79, "JØRGENSEN 79'", 0, (3, 1)),
    (88, "Samatta 88'", 1, (3, 2)),
]


def sF(t):
    im = bg(INK, t, (28, 28, 38), 6)
    chapter(im, "V · LE HAVRE", t)
    text(im, (100, 60), "19.09.2026 · LIGUE 1", F("SemiBold", 36), YELLOW, P(t, 0.1, 0.5))
    text(im, (100, 110), "TOULOUSE 3–2 LE HAVRE", F("Black", 84), WHITE, P(t, 0.3, 0.6))
    x0, sc, y = 160, 1600 / 90, 650
    clock = clamp((t - 1.5) / 12.0) * 90
    rect(im, (x0, y - 6, x0 + 1600, y + 6), (60, 60, 74))
    rect(im, (x0, y - 6, x0 + clock * sc, y + 6), WHITE)
    for m in (0, 45, 90):
        rect(im, (x0 + m * sc - 2, y - 18, x0 + m * sc + 2, y + 18), WHITE)
        text(im, (x0 + m * sc, y + 28), f"{m}'", F("Medium", 30), (190, 190, 205), 1.0, "m", rise=0)
    score = (0, 0)
    for mn, nm, side, sco in EVENTS:
        if clock >= mn:
            score = sco
    text(im, (100, 250), f"{int(clock)}'", F("Black", 140), YELLOW, 1.0, rise=0)
    text(im, (480, 250), f"{score[0]}–{score[1]}", F("Black", 140), WHITE, 1.0, rise=0)
    for mn, nm, side, sco in EVENTS:
        if clock < mn:
            continue
        pp = P(clock, mn, 1.5)
        x = x0 + mn * sc
        star = mn == 79
        col = YELLOW if star else (LAV if side == 0 else (120, 170, 240))
        circle(im, x, y, (22 if star else 14) * eob(clamp(pp * 2)), fill=col)
        if star and pp > 0:
            pr = 22 + 38 * ((t * 1.3) % 1)
            circle(im, x, y, pr, outline=YELLOW, width=4)
        if side == 0:
            if mn == 49:
                text(im, (x - 14, y - 110), nm, F("Bold", 38), col, pp, "r", rise=20)
            elif mn == 51:
                text(im, (x + 14, y - 110), nm, F("Bold", 38), col, pp, "l", rise=20)
                text(im, (x + 14, y - 62), "centre de Jørgensen", F("Medium", 30), YELLOW, P(clock, 52.5, 1.5), "l", rise=10)
            else:
                text(im, (x + 10, y - 190), nm, F("Black", 68), col, pp, "m", rise=20)
                text(im, (x + 10, y - 112), "passe de Cásseres", F("Medium", 34), WHITE, P(clock, 80.5, 1.5), "m", rise=10)
        else:
            text(im, (x, y + 78), nm, F("Bold", 38), col, pp, "m", rise=-20)
        if star:
            card(im, reveal(kb(4, P(t, 0, 18), 1.0, 1.08, (0.5, 0.4), (0.5, 0.4), size=(440, 268)), P(t, 1.5 + 79 / 90 * 12, 1.6)), 1380, 40,
                 P(clock, 79, 1.3), 2.5)
    if t > 14.0:
        f = F("Black", 72)
        pre = "Il marque le "
        hl(im, 100 + f.getlength(pre) - 6, 866, f.getlength("3e but du TFC") + 12, 82, P(t, 14.4, 0.5))
        text(im, (100, 860), pre, f, WHITE, P(t, 14.0, 0.5))
        text(im, (100 + f.getlength(pre), 860), "3e but du TFC", f, INK if t > 14.9 else WHITE, P(t, 14.0, 0.5))
    tg = 1.5 + 79 / 90 * 12
    dg = t - tg
    if 0 <= dg < 2.6:
        confetti(im, tg, t, 100, 3, (1600, 330))
    if 0 <= dg < 0.5:
        im = punch(im, 1 + 0.05 * (1 - dg / 0.5))
    if 0 <= dg < 0.4:
        im = flash(im, 0.45 * (1 - dg / 0.4), YELLOW)
    if 0 <= dg < 0.25:
        im = rgb_split(im, 18 * (1 - dg / 0.25))
    return im, 0


_bgG = {}


def sG(t):
    """Final : photo annotée au marqueur, puis carton de fin."""
    im = bg(VIOLET, t, VIOLET_D, 7)
    ph = reveal(kb(5, 0, size=(853, 640)), P(t, 0.5, 1.6))
    cx0, cy0, brd = 100, 215, 14
    card(im, ph, cx0, cy0, P(t, 0.3, 0.8), 0, jit=False)
    chapter(im, "VI · LE NUMÉRO 8", t, y=40)
    ox, oy = cx0 + brd, cy0 + brd
    ax, ay = ox + 357 * (853 / 560), oy + 245 * (640 / 420)
    pa = P(t, 1.8, 0.8)
    if pa > 0:
        bo = _BOIL[0] % 3
        n = 48
        pts = []
        for k in range(int(n * eo(pa)) + 1):
            a = -math.pi / 2 + 2 * math.pi * k / n * 1.04
            r = 62 + 5 * jr(k, bo) + 6 * k / n
            pts.append((ax + r * math.cos(a), ay + r * math.sin(a)))
        if len(pts) > 1:
            ImageDraw.Draw(im).line(pts, fill=YELLOW, width=8, joint="curve")
    pl = P(t, 2.6, 0.5)
    if pl > 0:
        x1, y1 = ax + 44, ay + 44
        x2, y2 = ax + 120, ay + 130
        ImageDraw.Draw(im).line((x1, y1, x1 + (x2 - x1) * eo(pl), y1 + (y2 - y1) * eo(pl)), fill=YELLOW, width=7)
        w8 = F("Black", 52).getlength("LE N°8")
        pap(im, (x2 - 18, y2 - 10, x2 + w8 + 22, y2 + 70), YELLOW, amp=2.5)
        text(im, (x2, y2 - 6), "LE N°8", F("Black", 52), INK, 1.0, rise=0)
    f = F("Black", 88)
    text(im, (1120, 330), "LA SUITE", f, WHITE, P(t, 4.0, 0.6))
    text(im, (1120, 428), "S'ÉCRIT", f, WHITE, P(t, 4.4, 0.6))
    hl(im, 1112, 536, f.getlength("MAINTENANT.") + 24, 100, P(t, 5.2, 0.5))
    text(im, (1120, 528), "MAINTENANT.", f, INK if t > 5.7 else WHITE, P(t, 4.8, 0.6))
    k = eo(P(t, 8.4, 0.8))
    if k > 0:
        im = Image.blend(im, paper(INK), k)
        tracked(im, (W / 2, 330), "TOULOUSE FC", F("Medium", 34), YELLOW, k, 14, "m")
        text(im, (W / 2, 390), "THOMAS", F("Black", 150), WHITE, P(t, 8.8, 0.7), "m")
        text(im, (W / 2, 540), "JØRGENSEN", F("Black", 150), WHITE, P(t, 9.2, 0.7), "m")
        hl(im, W / 2 - 330, 730, 660, 16, P(t, 10.0, 0.7))
        text(im, (W / 2, 960), "Sources : Flashscore, Maxifoot, Ligue1.com, Wikipedia. Montants et statistiques : selon les sources.",
             F("Medium", 24), (170, 160, 190), P(t, 10.6, 0.6), "m", rise=0)
    if 8.4 <= t < 8.7:
        im = rgb_split(im, 20 * (1 - (t - 8.4) / 0.3))
    fade = P(t, 14.0, 1.0)
    if fade > 0:
        im = Image.blend(im, Image.new("RGB", (W, H), BLACK), fade)
    return im, 0


SCENES = [sA, sB, sC, sD, sE, sF, sG]


# ---------------------------------------------------------------- assemblage d'une image
def frame(i):
    T = i / FPS
    _BOIL[0] = int(T * 8)
    for bi in range(1, len(SC)):
        c = SC[bi][0]
        if c - TR_HALF <= T <= c + TR_HALF:
            q = (T - (c - TR_HALF)) / (2 * TR_HALF)
            pa = SCENES[bi - 1](T - SC[bi - 1][0])[0]
            nb = SCENES[bi](T - SC[bi][0])[0]
            return TRANS[bi](pa, nb, q)
    k = max(j for j, (a, b) in enumerate(SC) if T >= a)
    return SCENES[k](T - SC[k][0])[0]


def render_bytes(i):
    return frame(i).tobytes()


# ---------------------------------------------------------------- musique
def make_music(path, sr=44100):
    n = int(sr * DUR)
    t = np.arange(n) / sr
    bpm = 88
    beat = 60 / bpm
    out = np.zeros(n)

    def add(sig, at):
        i0 = int(at * sr)
        if i0 >= n:
            return
        j = min(n, i0 + len(sig))
        out[i0:j] += sig[: j - i0]

    kt = np.arange(int(0.28 * sr)) / sr
    kick = np.sin(2 * np.pi * (46 + 80 * np.exp(-kt * 28)) * kt) * np.exp(-kt * 9)
    rng = np.random.default_rng(1)
    ht = np.arange(int(0.05 * sr)) / sr
    hat = rng.standard_normal(len(ht)) * np.exp(-ht * 90) * 0.2
    b = 0
    while b * beat < DUR:
        at = b * beat
        if at > 8:  # intro sans percussions, façon ouverture de docu
            add(kick * 0.8, at)
            add(hat, at + beat / 2)
        b += 1
    roots = [55.0, 43.65, 65.41, 49.0]
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
    bar = 4 * beat
    k = 0
    while k * bar < DUR:
        r = roots[k % 4]
        s0 = int(k * bar * sr)
        s1_ = min(n, int((k + 1) * bar * sr))
        tt = t[s0:s1_] - t[s0]
        env = np.minimum(1, tt * 3) * np.minimum(1, (bar - tt) * 3)
        out[s0:s1_] += 0.26 * np.sin(2 * np.pi * r * tt) * env
        pad = sum(np.sin(2 * np.pi * f * tt) for f in chords[k % 4]) / 3
        out[s0:s1_] += 0.12 * pad * env
        k += 1
    out /= max(1e-9, np.abs(out).max())
    out *= 0.5 * np.minimum(1, t / 2.0) * np.minimum(1, (DUR - t) / 3.0)
    pcm = (out * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    if "--stills" in sys.argv:
        times = [2, 4, 7.5, 9, 11.5, 15, 20, 24, 27, 33, 36, 40, 46, 50, 54, 58, 66, 70, 72, 78, 82, 87]
        d = os.path.join(OUT_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for tt in times:
            frame(int(tt * FPS)).save(os.path.join(d, f"t{tt:05.1f}.png"))
        return
    wav = os.path.join(OUT_DIR, "_music.wav")
    make_music(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", str(DUR), "-movflags", "+faststart", OUT_MP4]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 2) as pool:
        # animation "à la double" (15 i/s) : chaque image rendue est écrite deux fois, comme en stop-motion
        for n, b in enumerate(pool.imap(render_bytes, range(0, FPS * DUR, 2), chunksize=4)):
            pr.stdin.write(b)
            pr.stdin.write(b)
            if n % 150 == 0:
                print(f"{n * 2}/{FPS * DUR}", flush=True)
    pr.stdin.close()
    pr.wait()
    os.remove(wav)
    print("OK ->", OUT_MP4)


if __name__ == "__main__":
    main()
