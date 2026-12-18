# The AppQuest demo film

The script, with section times and keywords, is [`VOICEOVER.md`](VOICEOVER.md). The voice leads: it is recorded
first, in one take, and the picture is cut to it.

## 1. The voice (`transcribe_voice.py`, `voice_edit.py`)

```bash
pip install faster-whisper soundfile scipy numpy pyloudnorm imageio-ffmpeg
python video/transcribe_voice.py path/to/voice.m4a          # video/voice/raw.wav + transcript.json
python video/voice_edit.py                                   # video/voice/voice.wav + timeline.json
```

`voice_edit.py` cleans the take (mouth clicks tamed, a high-pass, notches on the room's hum, a Wiener filter
with capped attenuation), cuts long pauses down in their middles, sets a steady breath between sections, and masters it to
-16 LUFS. It never speeds up, slows down or re-pitches the voice. `timeline.json` holds where each section
starts and every word's time; `PAD` in the script gives a section extra quiet where the picture needs it.

## 2. Record the app (`record_appquest.py`)

All of it in test mode: a local server on 127.0.0.1 with the Applink mock (code `123456`, nothing sent or
charged), recorded AI answers (`LLM_MODE=replay`) and the demo shop's test data moved to this week.

```bash
scripts/phone-test/start-server.sh   # once, to make .phone-test/venv (stop it after)
cd mobile && flutter build web --release --dart-define=LAMP_API_URL=http://127.0.0.1:8010/api/v1 && cd ..
pip install playwright pillow numpy imageio-ffmpeg && playwright install chromium
python video/record_appquest.py --weeks 8   # otp, main, scan -> video/takes/
```

Each take marks the moments the voice names (a number typed, a tap on Approve, an SMS arriving).
`--weeks 8` moves the demo shop so Today reads "Short ৳19,000 on Mon 21 Dec", the date the voice says
(the seed's own date is 16 Oct; without it the shop moves to the current week).

## 3. Cut it (`make_appquest.py`)

```bash
python video/make_appquest.py --stills 2 30 61  # check frames first
python video/make_appquest.py                   # video/out/lamp-appquest.mp4 (1920x1080, 60 fps, voiced)
```

Each section lasts from its first word to the next section's. `SECTIONS` pins app moments, pills, figures
and punch-ins to words (`"@otp"`, `"@two"`); between them the app runs at its real speed and only its pauses
stretch or shrink. The render runs 4 encoders at the lowest priority (`--jobs` to change it), so the machine
stays usable.

`video/takes/`, `video/out/`, `video/footage/` and `video/voice/` stay out of git.
