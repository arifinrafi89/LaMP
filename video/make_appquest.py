"""Cut the AppQuest demo film from the takes and the voice (video/README.md).

    python video/make_appquest.py                     video/out/lamp-appquest.mp4, voiced
    python video/make_appquest.py --stills 2 18 50    stills at these seconds, for checking: video/out/still_*.png

1920x1080 at 60 fps. The app plays in a drawn phone on the right; on the left, each section's name,
one or two keywords, its big figures, and the four Applink pills, which light as each API does its job.

The voice leads. voice_edit.py writes video/voice/timeline.json: where each section starts and every
word's time. Each section here lasts from its first word to the next section's, and its cues (a pill
lighting, a figure, a punch-in, an app moment such as a tap) are pinned to the word that names them:
"@otp" is the start of the word "OTP" in that section, "@code|quote" either spelling, "@and#2" the
second "and", "+0.3" a little after, "end-0.4" just before the section ends. Between those moments
the app keeps its real speed where it moves; only its pauses are shortened or lengthened. What moves
is judged from the frames themselves (a frame the same as the last is a pause), and a section's first
and last stretch are cut shorter rather than played faster. Each section's app speed is printed.
"""
import argparse
import bisect
import json
import math
import os
import re
import subprocess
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
VOICE = VIDEO / "voice"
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
    """A big figure beside the phone: `row` 0 or 1, in at `t`, out at `out` (seconds or cues)."""
    t: float | str
    text: str
    label: str
    color: tuple = INK
    row: int = 0
    out: float | str = 1e9
    count: bool = False
    strike: float | str | None = None


@dataclass
class Section:
    key: str
    take: str
    a: str           # from this mark
    b: str           # to this mark ("(last)": the take's last frame)
    name: str
    chips: list
    figs: list = field(default_factory=list)
    pill: tuple | None = None     # (pill, cue)
    punch: list = field(default_factory=list)  # (from cue, to cue, css x, css y, scale)
    sync: list = field(default_factory=list)   # (take mark, cue): that app moment lands on that word;
                                               # "^mark": the screen the recorder waited for appears on it
    dur: float = 0.0              # from the voice timeline


PILLS = ["OTP", "Subscription", "CaaS", "SMS"]

SECTIONS = [
    Section("intro", "otp", "intro", "otp", "LaMP", ["IUT_GrandHackAuto", "AppQuest 2.0"]),
    Section("otp", "otp", "otp", "end", "Sign in", ["Applink OTP"], pill=("OTP", "@otp"),
            sync=[("number", "@phone"), ("code", "@code|quote"), ("^opened", "@opens")]),
    Section("today", "main", "today", "plus_nav", "Today", ["cash now", "৳19,000 short"],
            figs=[Fig("@19", "৳19,000", "short on Mon 21 Dec", AMBER, count=True)],
            punch=[("@about-0.2", "end-0.3", 195, 222, 1.16)], sync=[("today_settled", "@about-0.5")]),
    Section("scan", "scan", "scan", "end", "Scan", ["AI reads the bill", "owner checks"],
            sync=[("scan_tab", "@scan-0.4"), ("photo", "@photographs"), ("reading", "@and"), ("^rows", "@line"),
                  ("save", "@checks")]),
    Section("plan", "main", "plan", "caas_nav", "Plan + Approvals", ["cheapest money first", "৳0"],
            figs=[Fig("@cost", "৳422", "borrowing it all", RED, out="@two", strike="@cheaper"),
                  Fig("@first", "৳0", "this plan", BRAND, row=1, out="@two"),
                  Fig("@11", "৳11,040", "kept", BRAND, count=True)],
            sync=[("steps", "@buy-0.4"), ("send", "@ask"), ("approve1", "@two"), ("approve2", "@approvals"),
                  ("plan_today", "@11")]),
    Section("plus", "main", "plus", "plan_nav", "LaMP Plus", ["Applink Subscription", "৳50/month"],
            figs=[Fig("@50", "৳50", "a month + VAT", BRAND)], pill=("Subscription", "@subscription"),
            sync=[("agree", "@50"), ("^plus_on", "@subscription")]),
    Section("caas", "main", "caas", "families_nav", "Credit record", ["Applink CaaS", "৳10"],
            figs=[Fig("@lender", "38 of 41", "bills paid on time", INK),
                  Fig("@10", "৳10", "from mobile balance", BRAND, row=1)],
            pill=("CaaS", "@caas|cash"), sync=[("buy", "@buys"), ("pay", "@through"), ("^paid", "@caas|cash")]),
    Section("families", "main", "families", "close_nav", "Families", ["Applink SMS", "amounts only"],
            figs=[Fig("@four", "4 × ৳1,625", "weekly parts", BRAND)], pill=("SMS", "@signs"),
            punch=[("@bangla-0.3", "end-0.3", 195, 200, 1.18)],
            sync=[("fill", "@lamp"), ("sms_send", "@and#2-0.3"), ("^card_sms", "@signs"), ("customers", "@free-0.3"),
                  ("four", "@four-0.3"), ("save_plan", "@parts+0.05"), ("phone_back", "@plan-0.1"), ("^plan_sms", "@sms")]),
    Section("close", "main", "close", "end", "৳11,040 kept", ["4 Applink APIs"],
            figs=[Fig(0.8, "৳8,200", "short, was ৳19,000", AMBER)],
            punch=[("@less", "@four-0.2", 195, 243, 1.12)]),
]


# --------------------------------------------------------------------------- the voice's clock

def _timeline():
    path = VOICE / "timeline.json"
    if not path.exists():
        raise SystemExit("No video/voice/timeline.json: run video/voice_edit.py first (video/README.md)")
    return json.loads(path.read_text())


TL = _timeline()
_SEC = {s["key"]: s for s in TL["sections"]}
STARTS = [_SEC[s.key]["start"] for s in SECTIONS]
TOTAL = TL["total"]
for _k, _s in enumerate(SECTIONS):
    _s.dur = (STARTS[_k + 1] if _k + 1 < len(SECTIONS) else TOTAL) - STARTS[_k]

_CUE = re.compile(r"(?:@(?P<w>[\w'|]+)(?:#(?P<n>\d+))?(?P<e>:e)?|(?P<end>end))(?P<off>[+-][\d.]+)?")


def cue(key, spec):
    """Seconds into section `key` for a cue: a number, "@word", "@a|b", "@word#2", "@word:e", "end", ± offset."""
    if spec is None or isinstance(spec, (int, float)):
        return spec
    m = _CUE.fullmatch(spec)
    if not m:
        raise SystemExit(f"bad cue {spec!r} in {key}")
    sec = next(s for s in SECTIONS if s.key == key)
    if m["end"]:
        t = sec.dur
    else:
        names = m["w"].lower().split("|")
        hits = [w for w in TL["words"] if w["section"] == key and w["n"] in names]
        n = int(m["n"] or 1)
        if len(hits) < n:
            raise SystemExit(f"cue {spec!r}: no such word in {key} ({[w['n'] for w in TL['words'] if w['section'] == key]})")
        w = hits[n - 1]
        t = (w["e"] if m["e"] else w["s"]) - _SEC[key]["start"]
    return round(t + float(m["off"] or 0), 3)


for _s in SECTIONS:
    for _f in _s.figs:
        _f.t, _f.out, _f.strike = cue(_s.key, _f.t), cue(_s.key, _f.out), cue(_s.key, _f.strike)
    if _s.pill:
        _s.pill = (_s.pill[0], cue(_s.key, _s.pill[1]))
    _s.punch = [(cue(_s.key, a), cue(_s.key, b), x, y, sc) for (a, b, x, y, sc) in _s.punch]
    _s.sync = [(m, cue(_s.key, c)) for (m, c) in _s.sync]

# The intro follows its line: "Hi, we're team I-U-T Grand Hack Auto, and this is our project: LaMP."
T_TEAM = cue("intro", "@team") - 0.1        # the team line rises with the team's name
T_NAME = cue("intro", "@lamp") - 0.3        # "LaMP" rises letter by letter as it is said
T_MOVE = max(T_NAME + 0.8, _SEC["intro"]["voice"][1] - 0.15)  # then all of it moves into place
T_CLOSE_GLOW = cue("close", "@four")         # "Four Applink APIs": the pills glow in turn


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
        self.corner = None  # the mark at its corner size, made once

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

def retime(ts, a, b, dur, hold=0.25):
    """Fit the take's stretch a..b into `dur` seconds. A gap between frames longer than `hold` is a pause
    and absorbs the difference; motion keeps its real speed. If even pauses cut to `hold` don't fit, the
    whole stretch speeds up (reported); if there are no pauses to stretch, the last frame holds."""
    ev = np.array([a] + [t for t in ts if a < t < b] + [b])
    gaps = np.diff(ev)
    still = gaps >= hold
    motion, n, S = gaps[~still].sum(), int(still.sum()), gaps[still].sum()
    k = (dur - motion - n * hold) / (S - n * hold) if S > n * hold else 1.0
    speed = 1.0
    if k < 0:
        k, speed = 0.0, (motion + n * hold) / dur
    new = np.where(still, hold + (gaps - hold) * k, gaps) / speed
    if new.sum() < dur:  # nothing to stretch: wait just before b, the next moment pinned to a word
        new[-1] += dur - new.sum()
    speed = max(speed, new.sum() / dur)  # no pauses to shorten: the whole stretch runs faster
    out = np.concatenate([[0], np.cumsum(new)])
    return ev, out * (dur / out[-1]), speed


def frame_changes(take):
    """Each frame's time and how much it differs from the one before (mean of 0-255, small greyscale).
    The screencast also sends frames while nothing moves; those count as stillness, which the retime may
    shorten. Cached beside the take."""
    d = json.loads((TAKES / take / "take.json").read_text())
    cache = TAKES / take / "changes.json"
    if cache.exists() and cache.stat().st_mtime >= (TAKES / take / "take.json").stat().st_mtime:
        diff = json.loads(cache.read_text())
    else:
        diff, prev = [], None
        for i in range(len(d["frames"])):
            im = Image.open(TAKES / take / "frames" / f"{i + 1:06d}.jpg").convert("L").resize((97, 211), Image.BILINEAR)
            a = np.asarray(im, dtype=np.float32)
            diff.append(255.0 if prev is None else round(float(np.abs(a - prev).mean()), 3))
            prev = a
        cache.write_text(json.dumps(diff))
    return np.array(d["frames"]), np.array(diff)


MOVING = 0.08  # a frame that changed by more than this moved; JPEG noise on a still screen stays under 0.03


class Clip:
    """One section's stretch of a take, retimed piece by piece so its sync marks land on their words."""

    def __init__(self, sec: Section):
        d = json.loads((TAKES / sec.take / "take.json").read_text())
        self.dir = TAKES / sec.take / "frames"
        self.ts = d["frames"]
        fts, diff = frame_changes(sec.take)
        self.ev = fts[diff > MOVING].tolist()
        marks = {m["scene"]: m["t"] for m in d["marks"]}
        s0 = marks[sec.a]
        s1 = self.ts[-1] if sec.b == "(last)" else marks[sec.b]
        def at(m):
            """A mark's time; "^mark" (a screen the recorder waited for) is the frame where that screen
            appeared: the biggest change in the 0.6 s before the recorder noticed it."""
            if not m.startswith("^"):
                return marks[m]
            t = marks[m[1:]]
            near = np.where((fts >= t - 0.6) & (fts <= t + 0.05))[0]
            if not len(near) or diff[near].max() <= MOVING:
                return t
            j = near[np.argmax(diff[near])]
            return float(fts[j]) - 1e-3  # a hair before that frame, so the change shows on the word

        anchors = [(s0, 0.0)] + [(at(m), t) for m, t in sec.sync] + [(s1, sec.dur)]
        for (sa, ta), (sb, tb) in zip(anchors, anchors[1:]):
            if not (sb > sa and tb > ta):
                raise SystemExit(f"{sec.key}: sync marks out of order near {ta:.2f} s / {tb:.2f} s")
        # A section's ends are cuts: if its last stretch is too long for the words, it ends sooner, and
        # if its first is, the take starts later, rather than the app running faster.
        s1 = self._fit(anchors[-2][0], s1, anchors[-1][1] - anchors[-2][1], keep="start")
        anchors[-1] = (s1, sec.dur)
        if len(anchors) > 2:
            s0 = self._fit(s0, anchors[1][0], anchors[1][1], keep="end")
            anchors[0] = (s0, 0.0)
        src, out, self.speeds = [], [], []
        for (sa, ta), (sb, tb) in zip(anchors, anchors[1:]):
            ev, o, sp = retime(self.ev, sa, sb, tb - ta)
            src.extend(ev if not src else ev[1:])
            out.extend(o + ta if not out else (o + ta)[1:])
            self.speeds.append(sp)
        self.src, self.out = np.array(src), np.array(out)
        self.speed = max(self.speeds)
        self.marks = {k: float(np.interp(v, self.src, self.out)) for k, v in marks.items() if s0 <= v <= s1}
        self.taps = [(float(np.interp(t["t"], self.src, self.out)), t["x"], t["y"]) for t in d["taps"] if s0 <= t["t"] <= s1]
        self._cache = (None, None)

    def _fit(self, a, b, dur, keep):
        """Shorten the stretch a..b until it plays in `dur` at real speed: keep="start" moves its end
        earlier and returns the new end; keep="end" moves its start later and returns the new start."""
        def fits(x):
            return retime(self.ev, *((a, x) if keep == "start" else (x, b)), dur)[2] <= 1.0 + 1e-6
        whole = b if keep == "start" else a
        if fits(whole):
            return whole
        good, bad = (a, b) if keep == "start" else (b, a)  # a stretch of ~0 s always fits
        for _ in range(40):
            mid = (good + bad) / 2
            good, bad = (mid, bad) if fits(mid) else (good, mid)
        if abs(good - (a if keep == "start" else b)) < 0.1:
            return whole  # almost nothing would be left: keep it all, a little faster
        return good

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
        # Intro: the phone glides up into place as the name moves to its corner.
        if t < STARTS[1]:
            f = ease_out((t - T_MOVE - 0.05) / 1.05)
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
        # The last section's figures fade as the new name comes in, never cut off in one frame.
        if i > 0 and tr < 0.35:
            prev = SECTIONS[i - 1]
            self._figs(layer, prev, prev.dur + tr, 1 - ease_in_out(tr / 0.35))
        self._figs(layer, SECTIONS[i], tr, 1.0)

    def _figs(self, layer, sec, tr, fade):
        for fg in sec.figs:
            if tr < fg.t:
                continue
            f_in = ease_out((tr - fg.t) / 0.45)
            f_out = 1 - ease_in_out((tr - fg.out) / 0.35) if tr > fg.out else 1.0
            alpha = f_in * f_out * fade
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
        intro_f = ease_out((t - T_MOVE - 0.7) / 0.6)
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
            g0 = close_t + T_CLOSE_GLOW + 0.3 * k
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
        m = self.clips[i].marks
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

    # ---- the intro: the mark draws itself, the team and the name rise with the words, then move into place

    def intro(self, layer, t):
        move = ease_in_out((t - T_MOVE) / 0.9)
        # The mark, revealed by a sweep like the arc of its own circle; then it stays in the corner.
        size = lerp(250, 64, move)
        cx, cy = lerp(960, 108, move), lerp(390, 70, move)
        if move >= 1:
            if self.a.corner is None:
                self.a.corner = self.a.logo.resize((round(64 * self.a.logo.width / self.a.logo.height), 64), Image.LANCZOS)
            logo = self.a.corner
            layer.alpha_composite(logo, (round(cx - logo.width / 2), round(cy - logo.height / 2)))
        else:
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
        if t >= STARTS[1]:
            return  # from here the heading is the section's own (heading() slides it away)
        # "LaMP", letter by letter as it is said, then it becomes the first section's name on the left.
        size = lerp(170, 104, move)
        word = "LaMP"
        full = text_w(word, "latin", size)
        x = lerp(960 - full / 2, LEFT, move)
        y = lerp(690, 360, move)
        for k, ch in enumerate(word):
            f = ease_back((t - T_NAME - 0.1 * k) / 0.45)
            color = BRAND_2 if ch == "M" else BRAND
            if move > 0:
                color = tuple(int(lerp(color[c], INK[c], move)) for c in range(3))
            draw_text(layer, (x, y + 40 * (1 - clamp(f))), ch, "latin", size, color, clamp(f))
            x += text_w(ch, "latin", size)
        # The team line, as the team is named; it gives way to the keyword chips.
        f = ease_out((t - T_TEAM) / 0.5) * (1 - ease_in_out((t - T_MOVE + 0.1) / 0.3))
        line = "team IUT_GrandHackAuto  ·  AppQuest 2.0"
        draw_text(layer, (960 - text_w(line, "latin-m", 40) / 2, 780 + 20 * (1 - f)), line, "latin-m", 40, MUTED, f)
        uf = ease_in_out((t - T_MOVE - 0.55) / 0.4)
        if move >= 1:
            d = ImageDraw.Draw(layer)
            d.rounded_rectangle([LEFT, 382, LEFT + max(8, full * 104 / 170 * uf), 390], 4, fill=(*BRAND_2, 255))
        chips_f = [ease_back((t - T_MOVE - 0.6 - 0.16 * k) / 0.4) for k in range(2)]
        self._chips(layer, SECTIONS[0].chips, LEFT, 428, chips_f)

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
        self.heading(layer, i, tr, t)
        self.figures(layer, i, tr)
        self.pills(layer, t)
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
    ap.add_argument("--jobs", type=int, default=4, help="parallel encoders (each uses 2 threads)")
    ap.add_argument("--out", type=Path, default=OUT / "lamp-appquest.mp4")
    a = ap.parse_args()
    os.nice(19)  # the lowest priority: the machine stays usable while it renders
    OUT.mkdir(parents=True, exist_ok=True)
    film = Film()
    for s, c in zip(SECTIONS, film.clips):
        fast = ", ".join(f"x{sp:.2f}" for sp in c.speeds)
        print(f"  {s.key:9s} {STARTS[SECTIONS.index(s)]:6.2f} +{s.dur:5.2f} s   app speed per piece: {fast}")
    print(f"  total     {TOTAL:5.2f} s")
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
                        "-c", "copy", f"{tmp}/picture.mp4"], check=True)
        # The voice (voice_edit.py's master), as AAC at 256 kb/s.
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", f"{tmp}/picture.mp4", "-i", str(VOICE / "voice.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                        "-movflags", "+faststart", "-shortest", str(a.out)], check=True)
    print(f"  wrote {a.out}")


if __name__ == "__main__":
    main()
