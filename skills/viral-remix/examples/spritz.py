"""Two original motion-design variations for the 20.7s rea-video demo timeline."""

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

run = Path(sys.argv[1])
plan = json.loads((run / "plan.json").read_text())
pink = "Grapefruit" in plan["topic"]
if len(plan["beats"]) != 14 or abs(plan["style"]["duration"] - 20.7) > 0.01:
    sys.exit("Dieses Beispiel braucht den v11_tiktok_original-Zeitplan.")
fruit = "GRAPEFRUIT" if pink else "LIMETTE"
juice = "#fe675d" if pink else "#b1d735"
rind = "#ffac59" if pink else "#478730"
dark = "#681939" if pink else "#073f35"
light = "#ffdfbc" if pink else "#f7f1c9"
cream = "#fffae8"
W, H = 540, 960
rng = np.random.default_rng(42)
grain = rng.normal(0, 3.8, (H, W, 1)).astype(np.int16)
font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def label(d, y, s, size, col, limit=440):
    while True:
        f = ImageFont.truetype(font, size)
        if f.getlength(s) <= limit:
            break
        size -= 1
    d.text((W // 2 - 10, y), s, font=f, anchor="mm", fill=col)


def citrus(d, x, y, r, angle):
    for frac, col in [(1, rind), (0.94, cream), (0.86, juice)]:
        a = r * frac
        d.ellipse((x - a, y - a, x + a, y + a), col)
    for k in range(10):
        theta = angle + k * math.pi / 5

        def pos(a, t, theta=theta):
            return x + math.cos(theta + t) * r * a, y + math.sin(theta + t) * r * a

        d.line([(x, y), pos(0.88, 0)], cream, max(1, int(r * 0.029)))
        for j in range(5):
            a = 0.21 + 0.08 * ((k * 3 + j) % 5)
            d.line(
                [pos(a, 0.1 * j + 0.1), pos(a + 0.24, 0.1 * j + 0.1)],
                ("#ff9881" if pink else "#daed7e"),
                max(1, int(0.023 * r)),
            )
        if k % 3 == 0:
            d.line([pos(0.31, 0.28), pos(0.42, 0.28)], cream, max(2, int(r * 0.045)))
    d.ellipse((x - 0.08 * r, y - 0.08 * r, x + 0.08 * r, y + 0.08 * r), cream)


def leaf(d, x, y, r, a):
    def xy(v, w):
        return x + r * (v * math.cos(a) - w * math.sin(a)), y + r * (
            w * math.cos(a) + v * math.sin(a)
        )

    d.polygon(
        [xy(math.cos(t), 0.45 * math.sin(t) ** 3) for t in np.arange(0, 6.3, 0.1)],
        "#158054",
    )
    d.line([xy(-1, 0), xy(0.9, 0)], "#b8dc67", max(2, int(r * 0.04)))
    for f in (-0.6, -0.3, 0, 0.3):
        for k in [-1, 1]:
            d.line([xy(f, 0), xy(f + 0.24, k * 0.21)], "#b8dc67", 2)


def ice(d, x, y, r):
    d.rounded_rectangle((x - r, y - r, x + r, y + r), r * 0.26, "#c0e8e8", cream, 5)
    d.line(
        [(x - r * 0.66, y), (x - r * 0.66, y - r * 0.61), (x, y - r * 0.61)], "white", 6
    )


def frame(i, p, t):
    inv = i in [1, 3, 6, 8, 10, 12]
    base, ink = (dark, light) if inv else (light, dark)
    im = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(im)
    d.line((48, 98, 472, 98), ink, 2)
    d.text(
        (48, 78),
        "BAR  /  NULL PROZENT",
        font=ImageFont.truetype(font, 14),
        fill=ink,
        anchor="lm",
    )
    d.text(
        (472, 78),
        f"{i + 1:02}   /   14",
        font=ImageFont.truetype(font, 14),
        fill=ink,
        anchor="rm",
    )
    title = [
        "SOMMER!",
        fruit,
        "HALBIEREN",
        "AUSPRESSEN",
        "MINZE",
        "ANKLATSCHEN",
        "EISWÜRFEL",
        "INS GLAS",
        "SAFT DAZU",
        "AUFGIESSEN",
        "UMRÜHREN",
        "DAS FINALE",
        "ZISCH!",
        "PROST!",
    ][i]
    label(d, 178 + 20 * (1 - p) ** 6, title, 86, ink)
    d.ellipse(
        (80, 542, 430, 578),
        fill=("#451027" if pink else "#032f2b")
        if inv
        else ("#f6bb95" if pink else "#e8dba4"),
    )
    x = 254 + 9 * math.sin(t * 2)
    y = 389 + 8 * math.cos(t * 3)
    if i in [0, 1, 2, 12]:
        r = 133 + 16 * p
        if i == 2:
            for sign in [-1, 1]:
                citrus(d, x + sign * 114 * p, y + sign * 54 * p, 115, sign * p)
        else:
            leaf(d, x + 88, y - 92, 98, -0.78)
            citrus(d, x, y, r if i != 12 else r * (1 + p), t * 0.7)
    elif i == 3:
        citrus(d, x, 330, 92 + 15 * math.cos(7 * p), p)
        for k in range(6):
            a = (p * 2 + k / 6) % 1
            u = x + 65 * math.sin(k * 17)
            v = 402 + a * a * 140
            d.ellipse((u - 7, v - 13, u + 7, v + 13), juice)
    elif i in [4, 5]:
        for k in range(6):
            a = k * math.pi / 3 + t * 0.4
            dist = 86 if i == 4 else 42 + 60 * abs(math.cos(2 * math.pi * p))
            leaf(d, x + dist * math.cos(a), y + dist * math.sin(a), 80, a)
    elif i == 6:
        for j in range(4):
            ice(
                d,
                x + (-1) ** j * 69,
                320 + 138 * (j // 2) - 140 * max(0, 1 - p * 2 + j * 0.25) ** 2,
                59,
            )
    else:
        d.rounded_rectangle((158, 270, 352, 560), 32, cream, ink, 5)
        if i >= 9:
            level = 425 - 120 * (p if i == 9 else 1)
        elif i == 8:
            level = 531 - 106 * p
        else:
            level = 533
        d.rounded_rectangle((170, level, 340, 546), 14, juice)
        if i in [8, 9]:
            d.line((255, 235, 255, level + 9), juice if i == 8 else "#8ecbd3", 14)
        for j in range(3):
            ice(
                d,
                219 + j % 2 * 71,
                493 - 79 * j - (1 - min(1, p * 2)) ** 2 * 170
                if i == 7
                else 493 - 79 * j,
                35,
            )
        if i >= 9:
            for j in range(26):
                u = 181 + (j * 71) % 146
                v = 537 - ((t * 0.84 + j * 0.174) % 1) * (535 - level)
                d.ellipse((u - 3, v - 3, u + 3, v + 3), outline=cream, width=2)
        if i >= 10:
            d.line(
                (250, 505, 302 + 55 * math.sin(t * 6), 225),
                dark if not inv else rind,
                11,
            )
        if i >= 11:
            leaf(d, 187, 264, 65, -0.7 + t * 0.02)
            citrus(d, 335, 316, 68, t * 0.6)
    d.line((50, 795, 470, 795), ink, 2)
    d.line((50, 795, 50 + 420 * t / 20.7, 795), juice, 8)
    label(d, 836, fruit + "   +   MINZE", 19, ink)
    return np.clip(np.asarray(im) + grain, 0, 255).astype("uint8").tobytes()


lines = [
    (0, 2.2, "Sommer im Glas?"),
    (2.2, 3.26, "Grapefruit auspressen." if pink else "Limette auspressen."),
    (3.27, 5.76, "Minze kurz anklatschen."),
    (5.77, 7.23, "Eis ins Glas."),
    (7.23, 8.73, "Saft dazugeben."),
    (8.73, 10.6, "Jetzt kommt der Sprudel."),
    (10.6, 12.96, "Langsam auffüllen."),
    (12.97, 14.60, "Einmal umrühren."),
    (14.6, 16.75, "Minze und eine Scheibe"),
    (16.75, 18.67, "als Garnitur."),
    (19.03, 20.7, "Prost!"),
]
plan["captions"] = [{"start": a, "end": b, "text": text} for a, b, text in lines]
plan["direction"]["captions"].update(position=0.69, size=72)
for i, b in enumerate(plan["beats"]):
    n = round(b["end"] * 30) - round(b["start"] * 30)
    path = run / b["file"]
    b["visual"] = "Botanische Illustration, " + fruit + ", Motiv " + str(i + 1)
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "540x960",
            "-r",
            "30",
            "-i",
            "-",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    for j in range(n):
        proc.stdin.write(frame(i, j / n, b["start"] + j / 30))
    proc.stdin.close()
    if proc.wait():
        sys.exit("ffmpeg failed")
(run / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
