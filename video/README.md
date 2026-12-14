# The AppQuest demo film

The script, with section times and keywords, is [`VOICEOVER.md`](VOICEOVER.md).

## 1. Record the app (`record_appquest.py`)

All of it in test mode: a local server on 127.0.0.1 with the Applink mock (code `123456`, nothing sent or
charged), recorded AI answers (`LLM_MODE=replay`) and the demo shop's test data moved to this week.

```bash
scripts/phone-test/start-server.sh   # once, to make .phone-test/venv (stop it after)
cd mobile && flutter build web --release --dart-define=LAMP_API_URL=http://127.0.0.1:8010/api/v1 && cd ..
pip install playwright pillow numpy imageio-ffmpeg && playwright install chromium
python video/record_appquest.py      # otp, main, scan -> video/takes/
```

## 2. Cut it (`make_appquest.py`)

```bash
python video/make_appquest.py                   # video/out/lamp-appquest-silent.mp4 (1920x1080, 60 fps)
python video/make_appquest.py --stills 2 30 61  # check frames first
```

Section lengths come from `SECTIONS` in the script, which follow `VOICEOVER.md`. Inside a section the app runs at
its real speed where it moves; only the pauses between screens are shortened or lengthened.

## 3. The voice

One clip per section in `video/voice/` (`00_intro` … `08_close`). The voiced cut fits each section to its clip.

`video/takes/`, `video/out/`, `video/footage/` and `video/voice/` stay out of git.
