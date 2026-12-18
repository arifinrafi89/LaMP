"""Clean and tighten the recorded voice, and time the film's sections to it (video/README.md).

    python video/voice_edit.py           video/voice/raw.wav + transcript.json -> voice.wav + timeline.json

The voice is one take, read straight through the script (VOICEOVER.md). This:

1. cleans it: mouth clicks tamed (only short, sharp bursts in the high band), a high-pass for rumble,
   narrow notches on the room's hum, and a Wiener filter whose noise profile comes from the quietest
   stretches of the take. Its attenuation is capped, so the voice keeps its body; nothing is pitched,
   stretched or sped up.
2. tightens it: pauses are found from the sound itself. A pause inside a sentence is cut down to
   PAUSE_COMMA, one after a full stop to PAUSE_SENTENCE, and the one between two sections is set to
   SECTION_GAP (plus that section's PAD, where the app needs longer than the words). Cuts are made in
   the middle of a pause, with short equal-power crossfades, so no word is touched. After the last word
   the take's own room tone follows, not the sound of the phone being stopped.
3. masters it: a gentle 2.5:1 voice compressor, then -17 LUFS integrated, true peak under -1.5 dBTP, by a
   look-ahead limiter whose gain eases in and out (no step from one sample to the next, so no clicks).
4. writes timeline.json: where each section starts in the cut voice, and every word's time, so
   make_appquest.py can put each section, pill and figure on the word that names it.

transcript.json comes from transcribe_voice.py (word times from a speech model; they guide which pause
is which, and the cues, but the cuts themselves follow the waveform).
"""
import json
import re
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf
from scipy.ndimage import label, maximum_filter1d, uniform_filter1d
from scipy.signal import butter, filtfilt, iirnotch, medfilt, resample_poly, sosfiltfilt, stft, istft

ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / "video" / "voice"
SR = 48000

# Each section begins where its first words are said (VOICEOVER.md).
SECTIONS = [
    ("intro", "hi we"),
    ("otp", "a neighborhood"),
    ("today", "the today's"),
    ("scan", "no more typing"),
    ("plan", "borrowing it all"),
    ("plus", "that planning"),
    ("caas", "when a lender"),
    ("families", "families need"),
    ("close", "less worry"),
]

# Notches for a room's hum, measured in the take's pauses. The 18 Dec evening take has none (no peak stands
# 6 dB over the noise around it), and the first take's (149.4, 199.2, 224.1, 429.2 Hz) fall inside this
# speaker's pitch (140-229 Hz), so they would nick the voice: none here.
HUM = []
HIGHPASS_HZ, HIGHPASS_ORDER = 90, 4  # rumble: zero-phase, so 8th-order steep; ~0.25 dB off at 140 Hz, the voice's lowest
MAX_ATTEN_DB = 18.0                 # the denoiser never pulls a bin down by more than this
CLICK_RATIO, CLICK_MS = 15.0, 3     # a click: a burst above 4 kHz this many times its 40 ms surround, this short
ISLAND_DB = 10.0                    # the pause tidier: a sound in a pause stands this far over the room
NOISE_MAX = 0.25                    # a click, thump or squeak is this short or shorter,
NOISE_UNDER = 15.0                  # at least this far under the voice,
CLICK_MARGIN = 0.10                 # and is taken down only this far from every word
BREATH_MIN, BREATH_MAX = 0.10, 0.70  # a breath or a smack lasts this long
RELEASE_GAP = 0.20                  # nothing this soon after speech is touched: a word's last t, k or p
CORE_TRIM = 0.08                    # a word's core: its time as heard, this much in from each end
BREATH_DB = 8.0                     # breaths and smacks are turned down this much, not taken out
PAUSE_COMMA = 0.30                  # longest pause kept inside a sentence
PAUSE_SENTENCE = 0.45               # longest pause kept after a full stop
SECTION_GAP = 0.70                  # the breath between two sections
LEAD = 0.30                         # a section's picture starts this long before its first word
HEAD, TAIL = 0.15, 0.90             # before the first word, after the last
XFADE = 0.02                        # crossfade at each cut, in seconds
# -17 LUFS, not -16: this expressive take peaks 19 dB over its average, and at -16 the limiter would take up to
# 4.9 dB off its stressed vowels; at -17 it takes at most 3.3 dB, over 2 dB on under 1% of the voice.
LUFS, CEILING_DB = -17.0, -1.5

# Extra seconds of quiet at the end of a section, where the picture needs longer than the words.
# intro: after "...our project: LaMP." the name and logo move into place and the phone glides up.
PAD = {"intro": 0.8}


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


# --------------------------------------------------------------------------- 1. clean

def declick(x):
    """Tame mouth clicks: bursts above 4 kHz of at most CLICK_MS that stand CLICK_RATIO times above the
    40 ms around them. Only the high band of those few milliseconds is turned down, to 3x its surround;
    consonants last longer than a click and pass untouched, and so does everything below 4 kHz."""
    hf = sosfiltfilt(butter(4, 4000, "highpass", fs=SR, output="sos"), x)
    ms = SR // 1000
    env = np.sqrt(uniform_filter1d(hf ** 2, ms))[::ms]          # 1 ms steps
    ref = medfilt(env, 41)
    hit = (env > CLICK_RATIO * (ref + 1e-5)) & (env > 0.004)
    hit = maximum_filter1d(hit.astype(np.uint8), 3).astype(bool)  # bursts within 1 ms are one click
    runs, n = label(hit)
    g = np.ones(len(env))
    kept = 0
    for r in range(1, n + 1):
        idx = np.where(runs == r)[0]
        if len(idx) - 2 > CLICK_MS:  # the widening above added 2 ms
            continue
        g[idx] = np.minimum(1.0, 3 * ref[idx] / (env[idx] + 1e-9))
        kept += 1
    g = uniform_filter1d(g, 3)  # no edges: the gain eases in and out over ~2 ms
    gs = np.interp(np.arange(len(x)) / ms, np.arange(len(g)), g)
    print(f"  clicks tamed: {kept}")
    return x - hf + hf * gs


def clean(x):
    x = declick(x)
    x = sosfiltfilt(butter(HIGHPASS_ORDER, HIGHPASS_HZ, "highpass", fs=SR, output="sos"), x)
    for f0 in HUM:
        b, a = iirnotch(f0, 35, SR)
        x = filtfilt(b, a, x)
    nfft, hop = 2048, 512
    f, t, X = stft(x, SR, window="hann", nperseg=nfft, noverlap=nfft - hop, boundary="even", padded=True)
    P = np.abs(X) ** 2
    # The noise profile: the quietest 12% of frames, a little over-estimated.
    e = P.sum(0)
    quiet = e <= np.percentile(e, 12)
    N = P[:, quiet].mean(1) * 1.15
    gmin = 10 ** (-MAX_ATTEN_DB / 20)
    G = np.empty_like(P)
    g_prev, gam_prev = np.ones(P.shape[0]), np.ones(P.shape[0])
    for j in range(P.shape[1]):  # decision-directed a priori SNR (Ephraim-Malah): no musical noise
        gam = P[:, j] / N
        xi = 0.98 * g_prev ** 2 * gam_prev + 0.02 * np.maximum(gam - 1, 0)
        g = np.maximum(xi / (1 + xi), gmin)
        G[:, j] = g
        g_prev, gam_prev = g, gam
    G = np.maximum(uniform_filter1d(G, 3, axis=0), gmin)
    _, y = istft(X * G, SR, window="hann", nperseg=nfft, noverlap=nfft - hop, boundary=True)
    return y[: len(x)]


def voiced(seg):
    """Share of 20 ms frames in seg with a clear pitch in this speaker's range (110-320 Hz; the take's
    voice runs 140-229 Hz). A word's vowels have one; a breath, a click, a lip smack or a low thump
    has none (a thump's slow ringing sits below this range)."""
    n, hits, tot = int(0.02 * SR), 0, 0
    for i in range(0, len(seg) - n, n // 2):
        fr = seg[i:i + n] - seg[i:i + n].mean()
        if np.sqrt((fr ** 2).mean()) < 1e-4:
            continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        ac = ac / (ac[0] + 1e-12)
        tot += 1
        hits += ac[int(SR / 320): int(SR / 110)].max() > 0.5
    return hits / tot if tot else 0.0


def tidy_pauses(y, words):
    """Mouth clicks, thumps, lip smacks and breaths in the pauses. A sound counts only if it stands
    alone, with 20 ms of quiet on both sides, so nothing joined to a word is touched:
    - a click, thump or squeak (NOISE_MAX or shorter, NOISE_UNDER dB or more under the voice) at least
      CLICK_MARGIN from every word the speech model heard goes down to the room's level, pitch or not
      (a steady tone in the room can make a click look voiced);
    - a longer sound with no pitch (a breath, a smack) that stays out of every word's core (the word's
      time as heard, less CORE_TRIM at each end, as the model's word edges run wide) is turned down
      BREATH_DB, not taken out, so the voice still breathes.
    Every word keeps its own sound: the gain inside each core is checked to stay at 1. Gains ease in
    and out over 5 ms."""
    hop = SR // 200                                                  # 5 ms
    env = 20 * np.log10(np.sqrt((y[: len(y) // hop * hop].reshape(-1, hop) ** 2).mean(1)) + 1e-10)
    floor, loud = np.percentile(env, 10), np.percentile(env, 90)
    t = np.arange(len(env)) * 0.005
    near, core = np.zeros(len(env), bool), np.zeros(len(env), bool)
    for w in words:
        near |= (t > w["s"] - CLICK_MARGIN) & (t < w["e"] + CLICK_MARGIN)
        core |= (t > w["s"] + CORE_TRIM) & (t < w["e"] - CORE_TRIM)
    up = env > floor + ISLAND_DB
    lab, n = label(up)
    spans = [(np.where(lab == k)[0][0], np.where(lab == k)[0][-1] + 1) for k in range(1, n + 1)]
    # Speech, from the sound itself: islands of at least 60 ms that come within 20 dB of the loud voice.
    speech = [(a, b) for a, b in spans if b - a >= 12 and env[a:b].max() >= loud - 20]
    ends, starts = np.array([b for _, b in speech]), np.array([a for a, _ in speech])
    g = np.ones(len(env))
    done = []
    for a, b in spans:
        if a < 5 or b > len(env) - 5 or up[a - 4:a].any() or up[b:b + 4].any():
            continue                                                 # not alone: part of a word
        dur = (b - a) * 0.005
        before = ends[ends <= a]
        after = starts[starts >= b]
        gap_prev = (a - before.max()) * 0.005 if len(before) else 9.0
        gap_next = (after.min() - b) * 0.005 if len(after) else 9.0
        if gap_prev < RELEASE_GAP:
            continue                                                 # could be a word's final t, k or p
        if (dur <= NOISE_MAX and gap_next >= 0.05 and not near[a:b].any()
                and env[a:b].max() <= loud - NOISE_UNDER):
            gain, kind = 10 ** ((floor + 3 - env[a:b].max()) / 20), "click"
        elif BREATH_MIN <= dur <= BREATH_MAX:
            if core[a - 1:b + 1].any() or voiced(y[a * hop: b * hop]) > 0.15:
                continue
            gain, kind = 10 ** (-BREATH_DB / 20), "breath/smack"
        else:
            continue
        g[a - 1:b + 1] = np.minimum(g[a - 1:b + 1], gain)            # one frame wider: the easing must not leave its edges
        done.append((a * 0.005, dur, env[a:b].max(), kind))
    gs = np.interp(np.arange(len(y)) / hop, np.arange(len(g)), g)
    gs = uniform_filter1d(gs, int(0.005 * SR))                        # 5 ms ease in and out
    in_words = np.interp(np.arange(len(y)) / hop, np.arange(len(core)), core.astype(float)) > 0.99
    worst = gs[in_words].min() if in_words.any() else 1.0
    if worst < 0.999:
        raise SystemExit(f"the pause tidier would turn down a word ({20 * np.log10(worst):.1f} dB): check it")
    for (s, dur, pk, kind) in done:
        print(f"  {kind:12s} at {s:6.2f} s of the take, {dur * 1000:4.0f} ms, peak {pk:5.1f} dBFS")
    print(f"  pauses tidied: {sum(d[3] == 'click' for d in done)} clicks, thumps or squeaks to the room's level,"
          f" {sum(d[3] != 'click' for d in done)} breaths or smacks down {BREATH_DB:.0f} dB; every word untouched")
    return y * gs


# --------------------------------------------------------------------------- 2. tighten

def pauses(y):
    """Runs of quiet at least 0.12 s long, as (start, end) in seconds, from a 10 ms envelope."""
    hop = SR // 100
    fr = y[: len(y) // hop * hop].reshape(-1, hop)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    db = uniform_filter1d(db, 3)
    floor = np.percentile(db, 8)
    th = max(floor + 14, -50)
    q = db < th
    out, s = [], None
    for k, v in enumerate(np.append(q, False)):
        if v and s is None:
            s = k
        elif not v and s is not None:
            if (k - s) * 0.01 >= 0.12:
                out.append((s * 0.01, k * 0.01))
            s = None
    return out, th


def section_onsets(words):
    toks = [norm(w["w"]) for w in words]
    idx = []
    for key, phrase in SECTIONS:
        p = phrase.split()
        hit = next((i for i in range(len(toks)) if toks[i:i + len(p)] == p), None)
        if hit is None:
            raise SystemExit(f"can't find the start of {key!r} ({phrase!r}) in the transcript")
        idx.append(hit)
    return idx


def room_tone(y, quiet_runs, n):
    """n samples of the take's own quiet, looped with crossfades. It comes from the longest stretch of
    any pause with nothing in it 6 dB over the room's median (a tick in the source would repeat in
    every pause it fills)."""
    hop = SR // 500                                                  # 2 ms
    env = 20 * np.log10(np.sqrt((y[: len(y) // hop * hop].reshape(-1, hop) ** 2).mean(1)) + 1e-10)
    spans = [(int((a + 0.05) * 500), int((b - 0.05) * 500)) for a, b in quiet_runs if b - a > 0.3]
    med = np.median(np.concatenate([env[i:j] for i, j in spans]))
    best = (0, 0)
    for i, j in spans:
        ok = np.append(env[i:j] <= med + 6, False)
        s = None
        for k, v in enumerate(ok):
            if v and s is None:
                s = k
            elif not v and s is not None:
                if k - s > best[1] - best[0]:
                    best = (i + s + 5, i + k - 5)                    # 10 ms in from anything louder
                s = None
    tone = y[best[0] * hop: best[1] * hop]
    out = np.zeros(0)
    xf = int(XFADE * SR)
    while len(out) < n:
        out = join(out, tone, xf) if len(out) else tone.copy()
    return out[:n]


def join(a, b, xf):
    if len(a) < xf or len(b) < xf:
        return np.concatenate([a, b])
    t = np.linspace(0, np.pi / 2, xf)
    mid = a[-xf:] * np.cos(t) + b[:xf] * np.sin(t)  # equal power
    return np.concatenate([a[:-xf], mid, b[xf:]])


def tighten(y, words, starts):
    """Cut the pauses to length. Returns the cut audio, a source->cut time map, and each section's
    voice onset (the end of the pause before it) in the cut."""
    runs, th = pauses(y)
    last_off = words[-1]["e"]
    # Where the last word really falls quiet (the speech model's word ends run late): after it, the
    # take holds only the phone being stopped, so the room's own quiet is used instead.
    after = [r for r in runs if r[0] > words[-1]["s"]]
    voice_end = min(after[0][0], last_off) if after else last_off
    # The pause that holds each section break: the quiet run ending nearest the section's first word.
    breaks = {}
    for k, i in enumerate(starts[1:], start=1):
        w0 = words[i]["s"]
        cand = [r for r in runs if r[0] < w0 + 0.25 and r[1] > w0 - 0.9]
        if not cand:
            raise SystemExit(f"no pause before {SECTIONS[k][0]!r} at {w0:.2f} s")
        breaks[min(cand, key=lambda r: abs(r[1] - w0))] = k
    # The take starts at the quiet just before the first word, whatever sound comes before it (the phone
    # being started, a breath, room noise that breaks the quiet into pieces).
    w0 = words[0]["s"]
    lead = [r for r in runs if r[0] < w0 + 0.25 and r[1] > w0 - 0.9]
    start = max(0.0, min(lead, key=lambda r: abs(r[1] - w0))[1] - HEAD) if lead else 0.0
    src_end = min(len(y) / SR, voice_end + 0.12)

    xf = XFADE
    pieces, cur = [], start  # ("src", a, b) or ("tone", seconds)
    for (a, b) in runs:
        if b <= start + 0.01 or a >= voice_end - 0.01:
            continue
        L = b - a
        if (a, b) in breaks:
            want = SECTION_GAP + PAD.get(SECTIONS[breaks[(a, b)] - 1][0], 0.0)
        else:
            before = [w for w in words if w["e"] <= a + 0.25]
            stop = bool(before) and before[-1]["w"].strip()[-1:] in ".?!"
            want = PAUSE_SENTENCE if stop else PAUSE_COMMA
        if L - want < xf + 0.01 and want <= L + 0.01:
            continue  # short enough already: leave it as recorded
        keep = min(want, L)
        mid_a, mid_b = a + keep / 2 + xf / 2, b - keep / 2 - xf / 2
        pieces.append(("src", cur, mid_a))
        if want > L:  # longer than recorded: the room's own quiet fills the rest
            pieces.append(("tone", want - L + xf))
        cur = mid_b
    pieces.append(("src", cur, src_end))
    pieces.append(("tone", TAIL - (src_end - voice_end) + xf))

    out, spans, n = [], [], 0  # spans: (src_a, src_b, out_a)
    for p in pieces:
        seg = y[int(p[1] * SR): int(p[2] * SR)] if p[0] == "src" else room_tone(y, runs, int(p[1] * SR))
        off = n - int(xf * SR) if out else 0
        if p[0] == "src":
            spans.append((p[1], p[2], off / SR))
        out = [join(out[0], seg, int(xf * SR))] if out else [seg.copy()]
        n = len(out[0])

    def to_out(s):
        for (a, b, o) in spans:
            if s < b:
                return o + max(0.0, s - a)
        a, b, o = spans[-1]
        return o + (s - a)

    onsets = {k: to_out(r[1]) for r, k in breaks.items()}
    offsets = {k: to_out(r[0]) for r, k in breaks.items()}  # where the section before it falls quiet
    return out[0], to_out, onsets, offsets, th


# --------------------------------------------------------------------------- 3. master

def compress(y, ratio=2.5, knee=6.0, attack=0.008, release=0.15):
    """A gentle voice compressor: louder syllables come down a few dB, so the limiter has little to do.
    The threshold sits just under the voice's own loud level; control at 1 kHz, gain smoothed."""
    hop = SR // 1000
    fr = y[: len(y) // hop * hop].reshape(-1, hop)
    lvl = 10 * np.log10((fr ** 2).mean(1) + 1e-12)
    env = np.empty_like(lvl)
    ka, kr = np.exp(-1 / (attack * 1000)), np.exp(-1 / (release * 1000))
    e = lvl[0]
    for i, v in enumerate(lvl):  # level follower, fast up, slow down
        e = ka * e + (1 - ka) * v if v > e else kr * e + (1 - kr) * v
        env[i] = e
    voiced = env[env > np.percentile(env, 40)]
    thr = np.percentile(voiced, 70) - 2
    over = env - thr
    red = np.where(over <= -knee / 2, 0.0,
                   np.where(over >= knee / 2, over * (1 - 1 / ratio),
                            (1 - 1 / ratio) * (over + knee / 2) ** 2 / (2 * knee)))
    g = 10 ** (-np.repeat(red, hop) / 20)
    g = np.concatenate([g, np.full(len(y) - len(g), g[-1])])
    return y * uniform_filter1d(g, hop * 4)


def limit(y):
    """A true-peak limiter, 4x oversampled, with a 5 ms look-ahead. The gain eases down over those 5 ms
    (two short moving averages over a held minimum, so it is always at or under what each peak needs and
    never steps from one sample to the next, which would click) and eases back up over 80 ms."""
    ceiling = 10 ** (CEILING_DB / 20)
    need = np.minimum(1.0, ceiling / (np.abs(resample_poly(y, 4, 1)) + 1e-12)).reshape(-1, 4).min(1)[: len(y)]
    look = int(0.005 * SR)
    g = -maximum_filter1d(-need, 2 * look + 1)         # hold each peak's gain for 5 ms either side
    for _ in range(2):                                 # then smooth it, within that hold
        g = uniform_filter1d(g, look // 2 + 1)
    g = np.minimum(g, need)
    rel = np.exp(-1 / (0.08 * SR))
    for i in range(1, len(g)):                         # release 80 ms
        if g[i] > g[i - 1]:
            g[i] = min(g[i], 1 - (1 - g[i - 1]) * rel)
    return y * g, g


def master(y):
    """Compress, then set LUFS under a -1.5 dBTP ceiling. Limiting takes a little loudness away, so
    the level is measured again and the limiter run again until the voice sits on LUFS."""
    meter = pyloudnorm.Meter(SR)
    y = compress(y)
    gain = LUFS - meter.integrated_loudness(y)
    for _ in range(4):
        out, g = limit(y * 10 ** (gain / 20))
        short = LUFS - meter.integrated_loudness(out)
        if abs(short) < 0.05:
            break
        gain += short
    steps = np.abs(np.diff(20 * np.log10(g)))
    print(f"  limiter: at most {-20 * np.log10(g.min()):.1f} dB, on {100 * (g < 0.89).mean():.2f}% of the voice by >1 dB;"
          f" largest gain change between two samples {steps.max():.3f} dB")
    return out, meter.integrated_loudness(out), 20 * np.log10(np.abs(resample_poly(out, 4, 1)).max())


def main():
    x, sr = sf.read(VOICE / "raw.wav", dtype="float64")
    assert sr == SR, "raw.wav must be 48 kHz mono"
    words = [w for seg in json.loads((VOICE / "transcript.json").read_text()) for w in seg["words"]]
    starts = section_onsets(words)
    y = tidy_pauses(clean(x), words)
    cut, to_out, onsets, offsets, th = tighten(y, words, starts)
    voice, lufs, tp = master(cut)
    fi, fo = int(0.02 * SR), int(0.35 * SR)    # no step at the first sample, and silence at the last
    voice[:fi] *= np.linspace(0, 1, fi)
    voice[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
    sf.write(VOICE / "voice.wav", voice.astype("float32"), SR, subtype="FLOAT")

    sec_of = np.searchsorted(starts, np.arange(len(words)), side="right") - 1
    ws = [{"w": w["w"].strip(), "n": norm(w["w"]), "s": round(to_out(w["s"]), 3), "e": round(to_out(w["e"]), 3),
           "section": SECTIONS[sec_of[i]][0]} for i, w in enumerate(words)]
    secs = []
    for k, (key, _) in enumerate(SECTIONS):
        v0 = HEAD if k == 0 else onsets[k]
        v1 = offsets[k + 1] if k + 1 < len(SECTIONS) else to_out(words[-1]["e"])
        start = 0.0 if k == 0 else v0 - LEAD
        secs.append({"key": key, "start": round(start, 3), "voice": [round(v0, 3), round(v1, 3)]})
    total = round(len(voice) / SR, 3)
    (VOICE / "timeline.json").write_text(json.dumps({"total": total, "sections": secs, "words": ws}, indent=1))
    print(f"  pause threshold {th:.1f} dBFS")
    for k, s in enumerate(secs):
        end = secs[k + 1]["start"] if k + 1 < len(secs) else total
        print(f"  {s['key']:9s} {s['start']:6.2f} -> {end:6.2f}  ({end - s['start']:5.2f} s, voice {s['voice'][1] - s['voice'][0]:5.2f} s)")
    print(f"  {len(x) / SR:.2f} s -> {total:.2f} s, {lufs:.1f} LUFS, true peak {tp:.1f} dBTP")


if __name__ == "__main__":
    main()
