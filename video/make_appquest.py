"""Cut the AppQuest demo film from the takes (video/README.md).

    python video/make_appquest.py                     the silent cut: video/out/lamp-appquest-silent.mp4
    python video/make_appquest.py --stills 2 18 50    stills at these seconds, for checking: video/out/still_*.png

1920x1080 at 60 fps. The app plays in a drawn phone on the right; on the left, each section's name,
two or three keywords, its big figures, and the four Applink pills, which light as each API does
its job. Section lengths come from the script (video/VOICEOVER.md). Inside a section the app keeps
its real speed where it moves: the pauses between screens are shortened or lengthened to fit.

The voiced cut (make_appquest_voiced.py) fits the same sections to the recorded voice clips.
"""
import argparse
import bisect
import json
import math
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "video"
TAKES = VIDEO / "takes"
OUT = VIDEO / "out"
FONTS = ROOT / "mobile" / "assets" / "fonts"
LOGO = ROOT / "mobile" / "assets" / "images" / "logo-mark-light.png"
BILL = ROOT / "eval" / "images" / "e01_invoice.jpg"

W, H, FPS = 1920, 1080, 60
BRAND, BRAND_2, AMBER, RED = (11, 93, 66), (31, 158, 104), (154, 98, 6), (185, 47, 54)
BG, INK, MUTED, LINE = (246, 248, 246), (12, 20, 17), (92, 108, 100), (214, 224, 218)

# The drawn phone: the app's 390x844 screen (780x1688 in the takes) at this many pixels per CSS px.
CSS = 432 / 390
APP_W, APP_H = 432, round(844 * CSS)
STATUS_H, HOME_H, BEZEL = 30, 18, 15
SCREEN_W, SCREEN_H = APP_W, STATUS_H + APP_H + HOME_H
BODY_W, BODY_H = SCREEN_W + 2 * BEZEL, SCREEN_H + 2 * BEZEL
PHONE_CX, PHONE_CY = 1400, 540
LEFT = 150


# --------------------------------------------------------------------------- the edit

@dataclass
class Fig:
    """A big figure beside the phone: `row` 0 or 1, in at `t`, out at `out`."""
    t: float
    text: str
    label: str
    color: tuple = INK
    row: int = 0
    out: float = 1e9
    count: bool = False
    strike: float | None = None


@dataclass
class Section:
    key: str
    dur: float
    take: str
    a: str           # from this mark
    b: str           # to this mark ("(last)": the take's last frame)
    name: str
    chips: list
    figs: list = field(default_factory=list)
    pill: tuple | None = None     # (pill, at seconds into the section)
    punch: list = field(default_factory=list)  # (from, to, css x, css y, scale)


PILLS = ["OTP", "Subscription", "CaaS", "SMS"]

SECTIONS = [
    Section("intro", 4.0, "otp", "intro", "otp", "LaMP", ["IUT_GrandHackAuto", "AppQuest 2.0"]),
    Section("otp", 12.0, "otp", "otp", "end", "Sign in", ["Applink OTP", "no password"], pill=("OTP", 10.6)),
    Section("today", 11.0, "main", "today", "plus", "Today", ["cash now", "৳19,000 short"],
            figs=[Fig(1.4, "৳19,000", "short on Mon 21 Dec", AMBER, count=True)],
            punch=[(0.9, 4.6, 195, 222, 1.16)]),
    Section("scan", 15.0, "scan", "scan", "(last)", "Scan", ["AI reads the bill", "owner checks"]),
    Section("plan", 21.0, "main", "plan", "caas", "Plan + Approvals", ["cheapest money first", "৳0"],
            figs=[Fig(1.2, "৳422", "borrowing it all", RED, out=14.0, strike=3.4),
                  Fig(4.0, "৳0", "this plan", BRAND, row=1, out=14.0),
                  Fig(14.4, "৳11,040", "kept", BRAND, count=True)]),
    Section("plus", 7.0, "main", "plus", "plan", "LaMP Plus", ["Applink Subscription", "৳50/month"],
            figs=[Fig(1.0, "৳50", "a month + VAT", BRAND)], pill=("Subscription", 6.0)),
    Section("caas", 10.0, "main", "caas", "families", "Credit record", ["Applink CaaS", "৳10"],
            figs=[Fig(0.9, "38 of 41", "bills paid on time", INK), Fig(2.6, "৳10", "once, from mobile balance", BRAND, row=1)],
            pill=("CaaS", 8.2)),
    Section("families", 21.0, "main", "families", "close", "Families", ["Applink SMS", "amounts only"],
            figs=[Fig(10.5, "4 × ৳1,625", "weekly parts, by SMS", BRAND)], pill=("SMS", 4.6)),
    Section("close", 9.0, "main", "close", "end", "৳11,040 kept", ["4 Applink APIs"],
            figs=[Fig(1.0, "৳8,200", "short now, and Supplier A's 20 days cover it", AMBER)],
            punch=[(0.6, 3.6, 195, 243, 1.12)]),
]
TOTAL = sum(s.dur for s in SECTIONS)
STARTS = np.cumsum([0] + [s.dur for s in SECTIONS])[:-1].tolist()


# --------------------------------------------------------------------------- easing and type

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_back(x):
    x = clamp(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a, b, f):
    return a + (b - a) * f


_fonts = {}


def font(kind, size):
    """kind: latin, latin-m, bangla, mono, mono-m."""
    files = {"latin": "AnekLatin-SemiBold", "latin-m": "AnekLatin-Medium", "latin-r": "AnekLatin-Regular",
             "bangla": "AnekBangla-SemiBold", "bangla-m": "AnekBangla-Medium", "mono": "IBMPlexMono-SemiBold",
             "mono-m": "IBMPlexMono-Medium"}
    k = (kind, int(size))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(str(FONTS / f"{files[kind]}.ttf"), int(size))
    return _fonts[k]


def runs(text, kind, size):
    """Split text so ৳ comes from Anek Bangla (the Latin and mono fonts have no taka sign)."""
    fallback = "bangla-m" if kind in ("latin-m", "latin-r", "mono-m") else "bangla"
    out, cur = [], ""
    for ch in text:
        if ch == "৳":
            if cur:
                out.append((cur, font(kind, size)))
            out.append((ch, font(fallback, size * (1.0 if kind.startswith("latin") else 0.92))))
            cur = ""
        else:
            cur += ch
    if cur:
        out.append((cur, font(kind, size)))
    return out


def text_w(text, kind, size):
    return sum(f.getlength(s) for s, f in runs(text, kind, size))


def draw_text(img, xy, text, kind, size, fill, alpha=1.0, anchor="ls"):
    """Text on an RGBA layer, baseline-left at xy, with alpha. Returns its width."""
    if alpha <= 0.003:
        return text_w(text, kind, size)
    x, y = xy
    d = ImageDraw.Draw(img)
    col = (*fill, int(255 * alpha))
    for s, f in runs(text, kind, size):
        d.text((x, y), s, font=f, fill=col, anchor=anchor)
        x += f.getlength(s)
    return x - xy[0]


# --------------------------------------------------------------------------- assets

class Assets:
    def __init__(self):
        # The background: a soft gradient, with faint ruled lines like a khata page.
        gy, gx = np.mgrid[0:H, 0:W].astype(np.float32)
        f = (gx / W * 0.6 + gy / H * 0.4)[..., None]
        top, bot = np.array([248, 250, 248], np.float32), np.array([228, 239, 232], np.float32)
        self.bg = Image.fromarray((top * (1 - f) + bot * f).astype(np.uint8), "RGB")
        self.rules = Image.new("RGBA", (W, H + 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(self.rules)
        for y in range(0, H + 60, 60):
            d.line([(0, y), (W, y)], fill=(*BRAND, 16), width=2)
        margin = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(margin).line([(96, 0), (96, H)], fill=(*RED, 34), width=2)
        ImageDraw.Draw(margin).line([(104, 0), (104, H)], fill=(*RED, 22), width=1)
        self.margin = margin

        self.logo = Image.open(LOGO).convert("RGBA")
        self.phone_body = self._phone_body()
        self.status = self._status()
        self.home = Image.new("RGB", (SCREEN_W, HOME_H), BG)
        ImageDraw.Draw(self.home).rounded_rectangle([(SCREEN_W - 124) // 2, 7, (SCREEN_W + 124) // 2, 12], 3, fill=INK)
        self.screen_mask = Image.new("L", (SCREEN_W, SCREEN_H), 0)
        ImageDraw.Draw(self.screen_mask).rounded_rectangle([0, 0, SCREEN_W - 1, SCREEN_H - 1], 46, fill=255)
        self.bill = self._bill()

    def _phone_body(self):
        pad = 70
        im = Image.new("RGBA", (BODY_W + 2 * pad, BODY_H + 2 * pad), (0, 0, 0, 0))
        sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle([pad + 10, pad + 34, pad + BODY_W - 10, pad + BODY_H + 10], 66, fill=95)
        sh = sh.filter(ImageFilter.GaussianBlur(26))
        im.paste((10, 40, 28, 255), (0, 0), sh)
        d = ImageDraw.Draw(im)
        # Side buttons.
        d.rounded_rectangle([pad - 4, pad + 190, pad + 4, pad + 250], 3, fill=(30, 40, 36))
        d.rounded_rectangle([pad - 4, pad + 270, pad + 4, pad + 360], 3, fill=(30, 40, 36))
        d.rounded_rectangle([pad + BODY_W - 4, pad + 230, pad + BODY_W + 4, pad + 330], 3, fill=(30, 40, 36))
        d.rounded_rectangle([pad, pad, pad + BODY_W, pad + BODY_H], 62, fill=(20, 28, 25))
        d.rounded_rectangle([pad + 3, pad + 3, pad + BODY_W - 3, pad + BODY_H - 3], 59, outline=(58, 70, 64), width=2)
        self.body_pad = pad
        return im

    def _status(self):
        im = Image.new("RGB", (SCREEN_W, STATUS_H), BG)
        d = ImageDraw.Draw(im)
        d.text((30, 21), "9:41", font=font("mono-m", 15), fill=INK, anchor="ls")
        d.rounded_rectangle([(SCREEN_W - 96) // 2, 6, (SCREEN_W + 96) // 2, 27], 11, fill=(8, 10, 9))
        x = SCREEN_W - 92
        for i in range(4):
            d.rectangle([x + i * 6, 20 - 3 * i - 3, x + i * 6 + 3, 20], fill=INK)
        d.rounded_rectangle([SCREEN_W - 58, 10, SCREEN_W - 32, 21], 3, outline=INK, width=2)
        d.rectangle([SCREEN_W - 55, 13, SCREEN_W - 39, 18], fill=INK)
        d.rectangle([SCREEN_W - 31, 13, SCREEN_W - 29, 18], fill=INK)
        return im

    def _bill(self):
        b = Image.open(BILL).convert("RGB")
        h = 330
        b = b.resize((round(b.width * h / b.height), h), Image.LANCZOS)
        card = Image.new("RGBA", (b.width + 16, b.height + 16), (255, 255, 255, 255))
        card.paste(b, (8, 8))
        return card


# --------------------------------------------------------------------------- the takes, retimed

class Clip:
    """One section's stretch of a take, its pauses fitted to the section's length."""

    HOLD = 0.25  # a gap between frames longer than this is a pause, not motion

    def __init__(self, sec: Section):
        d = json.loads((TAKES / sec.take / "take.json").read_text())
        self.dir = TAKES / sec.take / "frames"
        self.ts = d["frames"]
        marks = {m["scene"]: m["t"] for m in d["marks"]}
        s0 = marks[sec.a]
        s1 = self.ts[-1] if sec.b == "(last)" else marks[sec.b]
        ev = [s0] + [t for t in self.ts if s0 < t < s1] + [s1]
        gaps = np.diff(ev)
        still = gaps >= self.HOLD
        motion = gaps[~still].sum()
        n = still.sum()
        S = gaps[still].sum()
        k = (sec.dur - motion - n * self.HOLD) / (S - n * self.HOLD) if S > n * self.HOLD else 1.0
        speed = 1.0
        if k < 0:
            k = 0.0
            speed = (motion + n * self.HOLD) / sec.dur
        new = np.where(still, self.HOLD + (gaps - self.HOLD) * k, gaps) / speed
        self.src = np.array(ev)
        self.out = np.concatenate([[0], np.cumsum(new)])
        self.out *= sec.dur / self.out[-1]
        self.speed = speed
        self.taps = [(float(np.interp(t["t"], self.src, self.out)), t["x"], t["y"]) for t in d["taps"] if s0 <= t["t"] <= s1]
        self._cache = (None, None)

    def frame_at(self, t):
        s = float(np.interp(t, self.out, self.src))
        i = max(0, bisect.bisect_right(self.ts, s + 1e-4) - 1)
        if self._cache[0] != i:
            im = Image.open(self.dir / f"{i + 1:06d}.jpg").convert("RGB").resize((APP_W, APP_H), Image.LANCZOS)
            self._cache = (i, im)
        return self._cache[1]


# --------------------------------------------------------------------------- one frame

class Film:
    def __init__(self):
        self.a = Assets()
        self.clips = [Clip(s) for s in SECTIONS]

    def where(self, t):
        i = max(0, bisect.bisect_right(STARTS, t) - 1)
        return i, t - STARTS[i]

    # ---- the phone

    def screen(self, i, tr):
        clip = self.clips[i]
        app = clip.frame_at(min(tr, SECTIONS[i].dur - 1e-3)).copy()
        d = ImageDraw.Draw(app, "RGBA")
        for (tt, x, y) in clip.taps:
            age = tr - tt
            if -0.05 <= age <= 0.6:
                cx, cy = x * CSS, y * CSS
                if age <= 0.28:
                    a = 1 - clamp(age / 0.28) * 0.4
                    d.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], fill=(255, 255, 255, int(150 * a)),
                              outline=(*BRAND, int(220 * a)), width=3)
                r = 18 + 34 * ease_out(age / 0.6)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*BRAND_2, int(200 * (1 - clamp(age / 0.6)))), width=3)
        return app

    def phone(self, t):
        i, tr = self.where(t)
        app = self.screen(i, tr)
        if i > 0 and tr < 0.32:  # the screen cross-fades into the next section
            prev = self.screen(i - 1, SECTIONS[i - 1].dur - 1e-3)
            app = Image.blend(prev, app, ease_in_out(tr / 0.32))
        scr = Image.new("RGB", (SCREEN_W, SCREEN_H), BG)
        scr.paste(self.a.status, (0, 0))
        scr.paste(app, (0, STATUS_H))
        scr.paste(self.a.home, (0, STATUS_H + APP_H))
        body = self.a.phone_body.copy()
        p = self.a.body_pad
        body.paste(scr, (p + BEZEL, p + BEZEL), self.a.screen_mask)
        return body, i, tr

    def place_phone(self, canvas, t):
        body, i, tr = self.phone(t)
        p = self.a.body_pad
        cx, cy = PHONE_CX, PHONE_CY
        # Intro: the phone glides up into place.
        if t < 4.0:
            f = ease_out((t - 2.35) / 1.25)
            cy = lerp(PHONE_CY + 1100, PHONE_CY, f)
            if f <= 0:
                return
        # Punch-in: lean towards a point of the screen, hold, ease back.
        sc, fx, fy = 1.0, 0, 0
        for (a, b, x, y, s) in SECTIONS[i].punch:
            if a <= tr <= b:
                f = ease_in_out((tr - a) / 0.55) * ease_in_out((b - tr) / 0.55)
                sc = lerp(1.0, s, f)
                fx = p + BEZEL + x * CSS - body.width / 2
                fy = p + BEZEL + STATUS_H + y * CSS - body.height / 2
        if sc != 1.0:
            body = body.resize((round(body.width * sc), round(body.height * sc)), Image.BICUBIC)
            # Keep the focus point where it was, drawn a little towards the centre.
            cx -= fx * (sc - 1) * 0.55
            cy -= fy * (sc - 1) * 0.75
        canvas.alpha_composite(body, (round(cx - body.width / 2), round(cy - body.height / 2)))

    # ---- the left side

    def heading(self, layer, i, tr, t):
        sec = SECTIONS[i]
        y0 = 360
        if sec.key == "intro":
            return  # drawn by intro()
        # The outgoing name slides up and away.
        if tr < 0.4:
            prev = SECTIONS[i - 1]
            f = ease_in_out(tr / 0.4)
            self._name_block(layer, prev, y0 - 70 * f, 1 - f, chips_f=[1 - f] * len(prev.chips), underline=1 - f, grow=False)
        # The new name rises, its underline sweeps, its keywords pop in.
        f = ease_out((tr - 0.25) / 0.5)
        chips_f = [ease_back((tr - 0.6 - 0.16 * k) / 0.4) for k in range(len(sec.chips))]
        self._name_block(layer, sec, y0 + 50 * (1 - f), f, chips_f, underline=ease_in_out((tr - 0.45) / 0.5))

    def _name_block(self, layer, sec, y, alpha, chips_f, underline, size=104, grow=True):
        if alpha <= 0:
            return
        w = draw_text(layer, (LEFT, y), sec.name, "latin", size, INK, alpha)
        d = ImageDraw.Draw(layer)
        if underline > 0:
            d.rounded_rectangle([LEFT, y + 22, LEFT + max(8, w * underline), y + 30], 4, fill=(*BRAND_2, int(255 * alpha)))
        self._chips(layer, sec.chips, LEFT, y + 68, chips_f, alpha, grow=grow)

    def _chips(self, layer, chips, x, y, fs, alpha=1.0, size=34, grow=True):
        for chip, f in zip(chips, fs):
            if f <= 0.01:
                tw = text_w(chip, "latin-m", size)
                x += tw + 56 + 16
                continue
            tw = text_w(chip, "latin-m", size)
            cw, ch = tw + 56, 62
            pill = Image.new("RGBA", (int(cw) + 4, ch + 4), (0, 0, 0, 0))
            pd = ImageDraw.Draw(pill)
            pd.rounded_rectangle([1, 1, cw, ch], 31, fill=(255, 255, 255, 255), outline=(*BRAND, 255), width=2)
            draw_text(pill, (28, 43), chip, "latin-m", size, BRAND)
            s = max(0.05, f) if grow else 1.0
            pill = pill.resize((max(1, round(pill.width * s)), max(1, round(pill.height * s))), Image.BICUBIC)
            a = np.array(pill)
            a[..., 3] = (a[..., 3] * clamp(f) * alpha).astype(np.uint8)
            pill = Image.fromarray(a)
            layer.alpha_composite(pill, (round(x + (cw - pill.width) / 2), round(y + (ch - pill.height) / 2)))
            x += cw + 16

    def figures(self, layer, i, tr):
        sec = SECTIONS[i]
        for fg in sec.figs:
            if tr < fg.t:
                continue
            f_in = ease_out((tr - fg.t) / 0.45)
            f_out = 1 - ease_in_out((tr - fg.out) / 0.35) if tr > fg.out else 1.0
            alpha = f_in * f_out
            if alpha <= 0.01:
                continue
            y = 620 + fg.row * 140 + 26 * (1 - f_in)
            text = fg.text
            if fg.count:
                digits = int("".join(c for c in fg.text if c.isdigit()))
                n = round(digits * ease_out((tr - fg.t) / 1.1))
                text = fg.text.replace(f"{digits:,}", f"{n:,}")
            w = draw_text(layer, (LEFT, y), text, "mono", 92, fg.color, alpha)
            if fg.count:
                w = text_w(fg.text, "mono", 92)
            draw_text(layer, (LEFT + w + 26, y - 8), fg.label, "latin-m", 34, MUTED, alpha)
            if fg.strike is not None and tr >= fg.strike:
                s = ease_out((tr - fg.strike) / 0.4)
                d = ImageDraw.Draw(layer)
                d.line([(LEFT - 8, y - 22), (LEFT - 8 + (w + 16) * s, y - 38 + 16 * (1 - s) - 16 * s + 16)],
                       fill=(*RED, int(255 * alpha)), width=8)

    def pills(self, layer, t):
        lit_at = {}
        for k, sec in enumerate(SECTIONS):
            if sec.pill:
                lit_at[sec.pill[0]] = STARTS[k] + sec.pill[1]
        intro_f = ease_out((t - 3.2) / 0.6)
        if intro_f <= 0:
            return
        y, x = 952, LEFT
        draw_text(layer, (x, y + 8), "Applink", "latin-m", 28, MUTED, intro_f)
        x += text_w("Applink", "latin-m", 28) + 22
        close_t = STARTS[-1]
        d = ImageDraw.Draw(layer)
        for k, name in enumerate(PILLS):
            on = clamp((t - lit_at[name]) / 0.3)
            pulse = math.sin(math.pi * clamp((t - lit_at[name]) / 0.5)) * 0.12
            # At the close the pills glow one after another.
            g0 = close_t + 1.6 + 0.45 * k
            glow = math.sin(math.pi * clamp((t - g0) / 0.6)) if t >= g0 else 0
            label = ("✓ " if on > 0.5 else "") + name
            tw = text_w(label, "mono-m", 26)
            pw, ph = tw + 40, 50
            sc = 1 + pulse + 0.1 * glow
            px0 = x + pw / 2 - pw * sc / 2
            py0 = y - 6 - ph * sc / 2
            fill = tuple(int(lerp(255, c, on)) for c in BRAND)
            if glow > 0:
                gl = Image.new("RGBA", (int(pw + 60), ph + 60), (0, 0, 0, 0))
                ImageDraw.Draw(gl).rounded_rectangle([30, 30, 30 + pw, 30 + ph], 25, fill=(*BRAND_2, int(150 * glow)))
                gl = gl.filter(ImageFilter.GaussianBlur(12))
                layer.alpha_composite(gl, (int(x - 30), int(y - 6 - ph / 2 - 30)))
            d.rounded_rectangle([px0, py0, px0 + pw * sc, py0 + ph * sc], 25 * sc, fill=(*fill, int(255 * intro_f)),
                                outline=(*(BRAND if on > 0 else LINE), int(255 * intro_f)), width=2)
            col = tuple(int(lerp(MUTED[c], 255, on)) for c in range(3))
            draw_text(layer, (px0 + 20 * sc, py0 + ph * sc / 2 + 9), label, "mono-m", 26, col, intro_f)
            x += pw + 14

    def bill(self, canvas, i, tr):
        sec = SECTIONS[i]
        if sec.key != "scan":
            return
        clip = self.clips[i]
        d = json.loads((TAKES / "scan" / "take.json").read_text())
        m = {x["scene"]: float(np.interp(x["t"], clip.src, clip.out)) for x in d["marks"] if x["scene"] in ("photo", "reading", "rows")}
        t_in, t_read, t_rows = m["photo"], m["reading"], m["rows"]
        if tr < t_in - 0.2:
            return
        f = ease_back((tr - t_in + 0.2) / 0.55)
        leave = ease_in_out((tr - t_rows - 1.2) / 0.5)
        if leave >= 1:
            return
        card = self.a.bill
        rot = lerp(-14, -4, clamp(f))
        im = card.copy()
        if t_read <= tr <= t_rows + 0.3:  # a green scan line sweeps down while LaMP reads
            dd = ImageDraw.Draw(im, "RGBA")
            ph = ((tr - t_read) / 1.4) % 1.0
            yy = 8 + ph * (im.height - 16)
            for k in range(28):
                dd.line([(8, yy - k), (im.width - 8, yy - k)], fill=(*BRAND_2, int(70 * (1 - k / 28))))
            dd.line([(8, yy), (im.width - 8, yy)], fill=(*BRAND_2, 230), width=4)
        sh = Image.new("RGBA", (im.width + 60, im.height + 60), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([30, 40, 30 + im.width, 40 + im.height], fill=(10, 40, 28, 70))
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        sh.alpha_composite(im, (30, 30))
        sh = sh.rotate(rot, Image.BICUBIC, expand=True)
        a = np.array(sh)
        a[..., 3] = (a[..., 3] * clamp(f) * (1 - leave)).astype(np.uint8)
        sh = Image.fromarray(a)
        cx, cy = 600, 728 + lerp(-380, 0, clamp(f)) + 120 * leave
        canvas.alpha_composite(sh, (round(cx - sh.width / 2), round(cy - sh.height / 2)))

    # ---- the intro: the mark draws itself, the name rises, then both move into place

    def intro(self, layer, t):
        if t >= 4.6:
            return
        move = ease_in_out((t - 2.3) / 1.1)
        # The mark, revealed by a sweep like the arc of its own circle.
        size = lerp(250, 64, move)
        cx, cy = lerp(960, 108, move), lerp(390, 70, move)
        logo = self.a.logo.resize((round(size * self.a.logo.width / self.a.logo.height), round(size)), Image.LANCZOS)
        sweep = ease_in_out(t / 0.9)
        if sweep < 1:
            mask = Image.new("L", logo.size, 0)
            ImageDraw.Draw(mask).pieslice([-logo.width, -logo.height, 2 * logo.width, 2 * logo.height],
                                          -90, -90 + 360 * sweep, fill=255)
            a = np.array(logo)
            a[..., 3] = (a[..., 3] * (np.array(mask) / 255)).astype(np.uint8)
            logo = Image.fromarray(a)
        sc = 0.85 + 0.15 * ease_back(t / 0.7)
        if sc != 1:
            logo = logo.resize((max(1, round(logo.width * sc)), max(1, round(logo.height * sc))), Image.LANCZOS)
        layer.alpha_composite(logo, (round(cx - logo.width / 2), round(cy - logo.height / 2)))
        if t >= 4.0:
            return
        # "LaMP", letter by letter, then it becomes the first section's name on the left.
        size = lerp(170, 104, move)
        word = "LaMP"
        full = text_w(word, "latin", size)
        x = lerp(960 - full / 2, LEFT, move)
        y = lerp(690, 360, move)
        for k, ch in enumerate(word):
            f = ease_back((t - 0.55 - 0.1 * k) / 0.45)
            color = BRAND_2 if ch == "M" else BRAND
            if move > 0:
                color = tuple(int(lerp(color[c], INK[c], move)) for c in range(3))
            draw_text(layer, (x, y + 40 * (1 - clamp(f))), ch, "latin", size, color, clamp(f))
            x += text_w(ch, "latin", size)
        # The team line, then the keyword chips in its place.
        f = ease_out((t - 1.25) / 0.5) * (1 - ease_in_out((t - 2.2) / 0.3))
        line = "team IUT_GrandHackAuto  ·  AppQuest 2.0"
        draw_text(layer, (960 - text_w(line, "latin-m", 40) / 2, 780 + 20 * (1 - f)), line, "latin-m", 40, MUTED, f)
        uf = ease_in_out((t - 3.0) / 0.5)
        if move >= 1:
            d = ImageDraw.Draw(layer)
            d.rounded_rectangle([LEFT, 382, LEFT + max(8, full * 104 / 170 * uf), 390], 4, fill=(*BRAND_2, 255))
        chips_f = [ease_back((t - 3.1 - 0.16 * k) / 0.4) for k in range(2)]
        self._chips(layer, SECTIONS[0].chips, LEFT, 428, chips_f)

    def intro_exit(self, layer, t):
        """4.0 to 4.4: the intro's name and chips slide up and away (the section change)."""
        if not 4.0 <= t < 4.4:
            return
        f = ease_in_out((t - 4.0) / 0.4)
        sec = SECTIONS[0]
        w = draw_text(layer, (LEFT, 360 - 70 * f), "LaMP", "latin", 104, INK, 1 - f)
        ImageDraw.Draw(layer).rounded_rectangle([LEFT, 382 - 70 * f, LEFT + w * (1 - f) + 8, 390 - 70 * f], 4,
                                                fill=(*BRAND_2, int(255 * (1 - f))))
        self._chips(layer, sec.chips, LEFT, 428 - 70 * f, [1 - f] * 2, grow=False)

    # ---- all of it

    def render(self, t):
        canvas = self.a.bg.copy().convert("RGBA")
        off = int((t * 9) % 60)
        canvas.alpha_composite(self.a.rules.crop((0, off, W, off + H)))
        canvas.alpha_composite(self.a.margin)
        bg_f = ease_out(t / 0.6)
        if bg_f < 1:
            canvas = Image.blend(Image.new("RGBA", (W, H), (*BG, 255)), canvas, bg_f)
        i, tr = self.where(t)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.intro(layer, t)
        self.intro_exit(layer, t)
        self.heading(layer, i, tr, t)
        self.figures(layer, i, tr)
        self.pills(layer, t)
        f = ease_out((t - 3.4) / 0.6)
        if f > 0:
            draw_text(layer, (LEFT, 1040), "Demo shop · test data · Applink in test mode", "latin-r", 24, MUTED, 0.85 * f)
        canvas.alpha_composite(layer)
        self.bill(canvas, i, tr)
        self.place_phone(canvas, t)
        # Fade out the last half second.
        end_f = clamp((TOTAL - t) / 0.5)
        if end_f < 1:
            canvas = Image.blend(Image.new("RGBA", (W, H), (*BG, 255)), canvas, end_f)
        return canvas.convert("RGB")


# --------------------------------------------------------------------------- encoding

_film = None


def _init():
    global _film
    _film = Film()


def _segment(job):
    k, f0, f1, path, ffmpeg = job
    film = Film()
    p = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-threads", "2", path], stdin=subprocess.PIPE)
    for n in range(f0, f1):
        p.stdin.write(film.render(n / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return k


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stills", nargs="*", type=float)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--out", type=Path, default=OUT / "lamp-appquest-silent.mp4")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    film = Film()
    for s, c in zip(SECTIONS, film.clips):
        print(f"  {s.key:9s} {s.dur:5.1f} s   app speed x{c.speed:.2f}")
    print(f"  total     {TOTAL:5.1f} s")
    if a.stills is not None:
        for t in a.stills:
            film.render(t).save(OUT / f"still_{t:06.2f}.png")
        return
    ffmpeg = ffmpeg_exe()
    n = int(round(TOTAL * FPS))
    k = a.jobs * 2
    cuts = [round(n * j / k) for j in range(k + 1)]
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        jobs = [(j, cuts[j], cuts[j + 1], f"{tmp}/part{j:03d}.mp4", ffmpeg) for j in range(k)]
        with Pool(a.jobs) as pool:
            for done in pool.imap_unordered(_segment, jobs):
                print(f"  part {done + 1}/{k}", flush=True)
        (Path(tmp) / "list.txt").write_text("".join(f"file '{j[3]}'\n" for j in jobs))
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt",
                        "-c", "copy", "-movflags", "+faststart", str(a.out)], check=True)
    print(f"  wrote {a.out}")


if __name__ == "__main__":
    main()
