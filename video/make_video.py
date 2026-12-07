#!/usr/bin/env python3
"""Vidéo "style explainer" (1:30, sans voix off) sur Thomas Jørgensen (Toulouse FC).

Rendu 100 % code : Pillow pour les images, numpy pour l'ambiance sonore, ffmpeg pour l'assemblage.

Usage :
    python3 video/make_video.py            # rend video/jorgensen_tfc.mp4
    python3 video/make_video.py --stills   # exporte quelques images PNG de contrôle
"""
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

W, H, FPS, DUR = 1920, 1080, 30, 90
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_MP4 = os.path.join(OUT_DIR, "jorgensen_tfc.mp4")

# ---------------------------------------------------------------- palette
VIOLET = (84, 38, 140)
VIOLET_D = (64, 26, 108)
LAV = (206, 188, 240)
YELLOW = (255, 226, 0)
INK = (18, 18, 24)
PAPER = (243, 238, 226)
WHITE = (255, 255, 255)
GREY = (150, 150, 160)
DK_RED = (200, 16, 46)

# ---------------------------------------------------------------- polices
_FD = "/usr/share/fonts/opentype/inter/"
_fc = {}


def F(weight, size):
    key = (weight, size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(f"{_FD}Inter-{weight}.otf", size)
    return _fc[key]


# ---------------------------------------------------------------- animation
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def P(t, start, dur):
    return clamp((t - start) / dur)


def eo(p):  # ease-out cubic
    return 1 - (1 - p) ** 3


def eob(p):  # ease-out avec petit dépassement
    c1, c3 = 1.4, 2.4
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def lerp(a, b, p):
    return a + (b - a) * p


# ---------------------------------------------------------------- primitives
def tw(s, font):
    return font.getlength(s)


def text(im, xy, s, font, fill, p=1.0, align="l", rise=46, lh=None):
    """Texte (multi-ligne possible) qui monte en fondu. Ancre = coin haut."""
    if p <= 0:
        return
    e = eo(p)
    lines = s.split("\n")
    lh = lh or int(font.size * 1.08)
    for i, ln in enumerate(lines):
        w = int(tw(ln, font))
        x, y = xy
        if align == "m":
            x -= w / 2
        elif align == "r":
            x -= w
        pad = 14
        layer = Image.new("RGBA", (w + 2 * pad, int(font.size * 1.5) + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((pad, pad), ln, font=font, fill=fill + (255,))
        a = layer.getchannel("A").point(lambda v: int(v * e))
        layer.putalpha(a)
        im.paste(layer, (int(x - pad), int(y + i * lh - pad + (1 - e) * rise)), layer)


def rect(im, box, fill, radius=0):
    d = ImageDraw.Draw(im)
    if radius:
        d.rounded_rectangle(box, radius=radius, fill=fill)
    else:
        d.rectangle(box, fill=fill)


def hl(im, x, y, w, h, p, color=YELLOW):
    """Surligneur qui se déroule de gauche à droite."""
    if p > 0:
        rect(im, (x, y, x + w * eo(p), y + h), color)


def circle(im, cx, cy, r, fill=None, outline=None, width=0):
    ImageDraw.Draw(im).ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline, width=width)


def flag_dk(im, x, y, s=1.0):
    w, h = int(84 * s), int(60 * s)
    rect(im, (x, y, x + w, y + h), DK_RED)
    rect(im, (x + 24 * s, y, x + 36 * s, y + h), WHITE)
    rect(im, (x, y + 24 * s, x + w, y + 36 * s), WHITE)


def deco(im, t, color, seed=0):
    """Gros disque qui dérive lentement en arrière-plan."""
    cx = 1500 + 90 * math.sin(t * 0.35 + seed)
    cy = 300 + 60 * math.cos(t * 0.28 + seed)
    circle(im, cx, cy, 520, fill=color)


def bg(color, t=0, dc=None, seed=0):
    im = Image.new("RGB", (W, H), color)
    if dc:
        deco(im, t, dc, seed)
    return im


# ---------------------------------------------------------------- scènes
# (début, fin) en secondes
SC = [(0, 8), (8, 18), (18, 33), (33, 45), (45, 58), (58, 70), (70, 84), (84, 90)]


def s1(t):
    im = bg(VIOLET, t, VIOLET_D, 0)
    text(im, (110, 130), "UN RECORD.", F("Black", 230), WHITE, P(t, 0.2, 0.7))
    text(im, (118, 410), "pour le Toulouse FC", F("Medium", 64), LAV, P(t, 1.0, 0.6))
    hl(im, 100, 545, 1260, 250, P(t, 2.0, 0.6))
    cp = P(t, 2.3, 2.2)
    if cp < 1:
        v = lerp(0, 9.0, eo(cp))
        label = f"{v:.1f}".replace(".", ",") + " M€"
    else:
        label = "7,5–9 M€"
    if t > 2.3:
        text(im, (140, 555), label, F("Black", 200), INK, 1.0, rise=0)
    text(im, (118, 840), "le plus gros transfert de l'histoire du club", F("SemiBold", 54), WHITE, P(t, 4.8, 0.6))
    text(im, (118, 915), "bonus compris · le montant varie selon les sources", F("Medium", 34), LAV, P(t, 5.6, 0.6))
    return im


def s2(t):
    im = bg(PAPER, t, (234, 228, 212), 1)
    text(im, (100, 80), "THOMAS", F("Black", 230), INK, P(t, 0.1, 0.6))
    f = F("Black", 230)
    hl(im, 90, 340, tw("JØRGENSEN", f) + 30, 215, P(t, 0.5, 0.7))
    text(im, (100, 322), "JØRGENSEN", f, INK, P(t, 0.4, 0.6))
    cards = [
        ("NÉ LE", "30.09.2005", None),
        ("POSTE", "Milieu", None),
        ("NATION", "Danemark", "flag"),
        ("FORMÉ À", "FC Copenhague", None),
    ]
    cw, gap = 410, 26
    for i, (lab, val, ic) in enumerate(cards):
        p = P(t, 2.2 + 0.55 * i, 0.6)
        if p <= 0:
            continue
        x = 100 + i * (cw + gap)
        y = 700 + (1 - eob(p)) * 120
        rect(im, (x, y, x + cw, y + 230), INK, 28)
        text(im, (x + 34, y + 30), lab, F("Bold", 28), YELLOW, 1.0, rise=0)
        text(im, (x + 34, y + 90), val, F("Black", 46 if len(val) < 12 else 38), WHITE, 1.0, rise=0)
        if ic == "flag":
            flag_dk(im, x + cw - 120, y + 26, 0.8)
    return im


def s3(t):
    im = bg(INK, t, (28, 28, 38), 2)
    text(im, (100, 80), "LE PARCOURS", F("Black", 120), YELLOW, P(t, 0.1, 0.6))
    text(im, (104, 232), "Du Danemark à la Haute-Garonne", F("Medium", 48), (200, 200, 212), P(t, 0.6, 0.6))
    xs = [170, 545, 920, 1295, 1670]
    tn = [1.6, 4.4, 7.2, 10.0, 12.4]
    y = 590
    lx = float(np.interp(t, tn, xs)) if t >= tn[0] else xs[0]
    rect(im, (170, y - 5, 1670, y + 5), (60, 60, 74))
    rect(im, (170, y - 5, lx, y + 5), WHITE)
    names = ["Herfølge", "FC Copenhague", "Hvidovre", "Viborg FF", "Toulouse FC"]
    subs = ["Formation", "Formation", "Prêt · 2024", "2024 – 2026", "Août 2026"]
    for i, x in enumerate(xs):
        p = P(t, tn[i], 0.5)
        if p <= 0:
            continue
        last = i == 4
        r = (34 if last else 22) * eob(p)
        if last:
            circle(im, x, y, r + 10, fill=YELLOW)
            circle(im, x, y, r, fill=VIOLET)
        else:
            circle(im, x, y, r, fill=WHITE)
        text(im, (x, y - 150), names[i], F("Black", 44 if not last else 52), YELLOW if last else WHITE, p, "m")
        text(im, (x, y + 70), subs[i], F("Medium", 36), (190, 190, 205), p, "m")
    if t > 12.6:
        f = F("Black", 70)
        pre = "À 20 ans, il rejoint la "
        hl(im, 100 + tw(pre, f) - 6, 834, tw("Ligue 1", f) + 12, 78, P(t, 13.2, 0.5))
        text(im, (100, 830), pre, f, WHITE, P(t, 12.6, 0.5))
        text(im, (100 + tw(pre, f), 830), "Ligue 1", f, INK if t > 13.7 else WHITE, P(t, 12.6, 0.5))
    return im


def s4(t):
    im = bg(YELLOW, t, (255, 238, 80), 3)
    text(im, (100, 70), "19 AOÛT 2026", F("Black", 150), INK, P(t, 0.1, 0.6))
    text(im, (104, 250), "Contrat de 4 ans · jusqu'en 2030", F("SemiBold", 54), INK, P(t, 0.9, 0.6))
    x0, sc, base = 160, 140, 790
    # axe
    for v in range(0, 11, 2):
        x = x0 + v * sc
        rect(im, (x - 1, 430, x + 1, base), (230, 205, 0))
        text(im, (x, base + 14), f"{v} M€", F("Medium", 30), INK, P(t, 1.2, 0.5), "m", rise=0)
    rect(im, (x0 - 2, 430, x0 + 2, base), INK)
    # barre 1 : offre refusée
    text(im, (x0 + 18, 440), "Première offre (refusée)", F("SemiBold", 40), INK, P(t, 1.8, 0.5))
    p1 = eo(P(t, 2.2, 1.2))
    rect(im, (x0, 495, x0 + 6 * sc * p1, 565), (110, 110, 110))
    if p1 > 0.98:
        text(im, (x0 + 6 * sc + 20, 497), "6 M€", F("Black", 56), INK, P(t, 3.4, 0.4), rise=0)
    # barre 2 : transfert
    text(im, (x0 + 18, 610), "Transfert signé", F("SemiBold", 40), INK, P(t, 4.2, 0.5))
    p2 = eo(P(t, 4.6, 1.4))
    end = 9 * p2
    rect(im, (x0, 665, x0 + min(end, 7.5) * sc, 735), VIOLET)
    if end > 7.5:
        rect(im, (x0 + 7.5 * sc, 665, x0 + end * sc, 735), (150, 110, 200))
    if p2 > 0.98:
        text(im, (x0 + 9 * sc + 20, 667), "7,5–9 M€", F("Black", 52), INK, P(t, 6.0, 0.4), rise=0)
    text(im, (100, 930), "Un record pour le club.", F("Black", 72), INK, P(t, 7.4, 0.6))
    text(im, (1820, 960), "Flashscore · Maxifoot · Wikipedia", F("Medium", 28), (90, 80, 0), P(t, 7.6, 0.6), "r", rise=0)
    return im


def s5(t):
    im = bg(VIOLET, t, VIOLET_D, 4)
    f = F("Black", 124)
    text(im, (100, 70), "POURQUOI TOULOUSE", f, WHITE, P(t, 0.1, 0.6))
    hl(im, 90, 205, tw("EST SI DANOIS ?", f) + 30, 140, P(t, 0.9, 0.6))
    text(im, (100, 190), "EST SI DANOIS ?", f, INK if t > 1.2 else WHITE, P(t, 0.7, 0.6))
    cards = [("Jens Berthel\nAskou", "Entraîneur", WHITE), ("Casper\nTengstedt", "Attaquant", WHITE), ("Thomas\nJørgensen", "Milieu", YELLOW)]
    cw, gap = 550, 35
    for i, (nm, role, col) in enumerate(cards):
        p = P(t, 3.0 + 1.3 * i, 0.7)
        if p <= 0:
            continue
        x = 100 + i * (cw + gap)
        y = 460 + (1 - eob(p)) * 160
        rect(im, (x, y, x + cw, y + 360), col, 30)
        flag_dk(im, x + 36, y + 34, 0.9)
        text(im, (x + 36, y + 130), nm, F("Black", 62), INK, 1.0, rise=0, lh=68)
        text(im, (x + 36, y + 288), role.upper(), F("Bold", 32), VIOLET, 1.0, rise=0)
    text(im, (100, 900), "Le TFC mise sur la filière danoise.", F("SemiBold", 58), WHITE, P(t, 7.4, 0.6))
    text(im, (100, 985), "Ligue1.com : « Toulouse revives the Danish trend »", F("Medium", 30), LAV, P(t, 8.0, 0.6), rise=0)
    return im


def s6(t):
    im = bg(PAPER, t, (234, 228, 212), 5)
    f = F("Black", 124)
    text(im, (100, 70), "LYON 2–0 TOULOUSE", f, INK, P(t, 0.2, 0.6))
    text(im, (104, 235), "Une défaite. Mais pas pour lui.", F("SemiBold", 62), VIOLET, P(t, 1.6, 0.6))
    items = [
        "Débuts salués par la presse française",
        "Félicité par son entraîneur, Jens Berthel Askou",
        "Décrit comme le meilleur joueur offensif du TFC",
    ]
    for i, s in enumerate(items):
        p = P(t, 3.2 + 1.7 * i, 0.6)
        if p <= 0:
            continue
        y = 450 + i * 150
        rect(im, (100, y + 8, 100 + 56 * eob(p), y + 64), VIOLET, 10)
        text(im, (190, y), s, F("ExtraBold", 56), INK, p, rise=30)
    text(im, (1820, 985), "Flashscore · Maxifoot", F("Medium", 28), GREY, P(t, 8.0, 0.6), "r", rise=0)
    return im


EVENTS = [  # minute, joueur, camp (0 = TFC), score après
    (49, "Tengstedt 49' (pen.)", 0, (1, 0)),
    (51, "Tengstedt 51'", 0, (2, 0)),
    (71, "Maja 71'", 1, (2, 1)),
    (79, "JØRGENSEN 79'", 0, (3, 1)),
    (88, "Samatta 88'", 1, (3, 2)),
]


def s7(t):
    im = bg(INK, t, (28, 28, 38), 6)
    text(im, (100, 60), "19.09.2026 · LIGUE 1", F("SemiBold", 40), YELLOW, P(t, 0.1, 0.5))
    text(im, (100, 115), "TOULOUSE 3–2 LE HAVRE", F("Black", 100), WHITE, P(t, 0.3, 0.6))
    x0, sc, y = 160, 1600 / 90, 640
    clock = clamp((t - 1.5) / 9.0) * 90
    rect(im, (x0, y - 6, x0 + 1600, y + 6), (60, 60, 74))
    rect(im, (x0, y - 6, x0 + clock * sc, y + 6), WHITE)
    for m in (0, 45, 90):
        rect(im, (x0 + m * sc - 2, y - 18, x0 + m * sc + 2, y + 18), WHITE)
        text(im, (x0 + m * sc, y + 28), f"{m}'", F("Medium", 30), (190, 190, 205), 1.0, "m", rise=0)
    score = (0, 0)
    for mn, nm, side, sco in EVENTS:
        if clock >= mn:
            score = sco
    text(im, (100, 270), f"{int(clock)}'", F("Black", 140), YELLOW, 1.0, rise=0)
    text(im, (480, 270), f"{score[0]}–{score[1]}", F("Black", 140), WHITE, 1.0, rise=0)
    for mn, nm, side, sco in EVENTS:
        if clock < mn:
            continue
        p = P(clock, mn, 1.2) if mn != 79 else P(clock, mn, 1.5)
        x = x0 + mn * sc
        star = mn == 79
        col = YELLOW if star else (LAV if side == 0 else (120, 170, 240))
        circle(im, x, y, (22 if star else 14) * eob(clamp(p * 2)), fill=col)
        if star and p > 0:
            pr = 22 + 38 * ((t * 1.3) % 1)
            circle(im, x, y, pr, outline=YELLOW, width=4)
        if side == 0:
            if mn == 49:
                text(im, (x - 14, y - 110), nm, F("Bold", 38), col, p, "r", rise=20)
            elif mn == 51:
                text(im, (x + 14, y - 110), nm, F("Bold", 38), col, p, "l", rise=20)
                text(im, (x + 14, y - 62), "centre de Jørgensen", F("Medium", 30), YELLOW, P(clock, 52, 1.0), "l", rise=10)
            else:
                text(im, (x + 10, y - 190), nm, F("Black", 68), col, p, "m", rise=20)
                text(im, (x + 10, y - 112), "passe de Cásseres", F("Medium", 34), WHITE, P(clock, 80, 1.0), "m", rise=10)
        else:
            text(im, (x, y + 78), nm, F("Bold", 38), col, p, "m", rise=-20)
    if t > 10.6:
        f = F("Black", 72)
        pre = "Il marque le "
        hl(im, 100 + tw(pre, f) - 6, 866, tw("3e but du TFC", f) + 12, 82, P(t, 11.0, 0.5))
        text(im, (100, 860), pre, f, WHITE, P(t, 10.6, 0.5))
        text(im, (100 + tw(pre, f), 860), "3e but du TFC", f, INK if t > 11.5 else WHITE, P(t, 10.6, 0.5))
    return im


def s8(t):
    im = bg(VIOLET, t, VIOLET_D, 7)
    text(im, (110, 110), "THOMAS", F("Black", 210), WHITE, P(t, 0.1, 0.7))
    text(im, (110, 330), "JØRGENSEN", F("Black", 210), YELLOW, P(t, 0.4, 0.7))
    text(im, (118, 590), "TOULOUSE FC", F("SemiBold", 70), WHITE, P(t, 1.2, 0.6))
    text(im, (118, 700), "La suite s'écrit maintenant.", F("Medium", 56), LAV, P(t, 2.0, 0.6))
    text(im, (118, 960), "Sources : Flashscore, Maxifoot, Ligue1.com, Wikipedia. Montants et statistiques : selon les sources.",
         F("Medium", 26), LAV, P(t, 2.8, 0.6), rise=0)
    return im


SCENES = [s1, s2, s3, s4, s5, s6, s7, s8]


# ---------------------------------------------------------------- transitions
def wipe(im, T):
    for (a, b) in SC[1:]:
        c = a  # coupure
        q = (T - (c - 0.3)) / 0.6
        if 0 <= q <= 1:
            for col, delay in ((INK, 0.0), (YELLOW, 0.07)):
                qq = clamp(q - delay, 0, 1 - delay) / (1 - delay)
                left = -W + 2 * W * eo(qq) if False else -W + 2 * W * qq
                rect(im, (left, 0, left + W + 60, H), col)
            break
    return im


def frame(i):
    T = i / FPS
    for k, (a, b) in enumerate(SC):
        if a <= T < b or (k == len(SC) - 1 and T >= a):
            im = SCENES[k](T - a)
            break
    im = wipe(im, T)
    rect(im, (0, H - 8, W * T / DUR, H), YELLOW)
    return im


def render_bytes(i):
    return frame(i).tobytes()


# ---------------------------------------------------------------- musique
def make_music(path, sr=44100):
    n = int(sr * DUR)
    t = np.arange(n) / sr
    bpm = 96
    beat = 60 / bpm
    out = np.zeros(n)

    def add(sig, at):
        i0 = int(at * sr)
        if i0 >= n:
            return
        j = min(n, i0 + len(sig))
        out[i0:j] += sig[: j - i0]

    # kick
    kt = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * (48 + 90 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 11)
    # hat
    rng = np.random.default_rng(1)
    ht = np.arange(int(0.05 * sr)) / sr
    hat = rng.standard_normal(len(ht)) * np.exp(-ht * 90) * 0.25
    b = 0
    while b * beat < DUR:
        at = b * beat
        add(kick * 0.9, at)
        add(hat, at + beat / 2)
        b += 1
    # basse + nappe (La mineur : Am F C G)
    roots = [55.0, 43.65, 65.41, 49.0]
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
    bar = 4 * beat
    k = 0
    while k * bar < DUR:
        r = roots[k % 4]
        s0 = int(k * bar * sr)
        s1_ = min(n, int((k + 1) * bar * sr))
        tt = t[s0:s1_] - t[s0]
        env = np.minimum(1, tt * 6) * np.minimum(1, (bar - tt) * 6)
        out[s0:s1_] += 0.28 * np.sin(2 * np.pi * r * tt) * env
        pad = sum(np.sin(2 * np.pi * f * tt) for f in chords[k % 4]) / 3
        out[s0:s1_] += 0.07 * pad * env
        k += 1
    out /= max(1e-9, np.abs(out).max())
    out *= 0.55 * np.minimum(1, t / 1.5) * np.minimum(1, (DUR - t) / 3.0)
    pcm = (out * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    if "--stills" in sys.argv:
        times = [1, 5, 9.5, 12, 24, 31, 38, 44, 52, 62, 66, 76, 80, 83, 86, 89]
        os.makedirs(os.path.join(OUT_DIR, "stills"), exist_ok=True)
        for tt in times:
            frame(int(tt * FPS)).save(os.path.join(OUT_DIR, "stills", f"t{tt:05.1f}.png"))
        return
    wav = os.path.join(OUT_DIR, "_music.wav")
    make_music(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", str(DUR), "-movflags", "+faststart", OUT_MP4]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 2) as pool:
        for n, b in enumerate(pool.imap(render_bytes, range(FPS * DUR), chunksize=8)):
            pr.stdin.write(b)
            if n % 300 == 0:
                print(f"{n}/{FPS * DUR}", flush=True)
    pr.stdin.close()
    pr.wait()
    os.remove(wav)
    print("OK ->", OUT_MP4)


if __name__ == "__main__":
    main()
