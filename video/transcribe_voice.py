"""Word times for the recorded voice (video/README.md), for voice_edit.py.

    python video/transcribe_voice.py "path/to/the recording.m4a"

Writes video/voice/raw.wav (48 kHz mono, the take as recorded) and video/voice/transcript.json (each
word's start, end and the model's confidence). Runs on the CPU with faster-whisper's medium.en model,
downloaded once. The words only need to be close: they say which pause is which and where each cue
goes; the cuts themselves follow the waveform.
"""
import json
import subprocess
import sys
from pathlib import Path

import soundfile as sf
from faster_whisper import WhisperModel
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / "video" / "voice"


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    VOICE.mkdir(parents=True, exist_ok=True)
    raw = VOICE / "raw.wav"
    subprocess.run([ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", sys.argv[1],
                    "-ac", "1", "-ar", "48000", "-c:a", "pcm_f32le", str(raw)], check=True)
    x, sr = sf.read(raw, dtype="float32")
    audio = resample_poly(x, 1, 3).astype("float32")  # the model takes 16 kHz
    model = WhisperModel("medium.en", device="cpu", compute_type="int8", cpu_threads=4)
    segs, _ = model.transcribe(audio, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    out = []
    for s in segs:
        out.append({"start": s.start, "end": s.end, "text": s.text,
                    "words": [{"w": w.word, "s": w.start, "e": w.end, "p": w.probability} for w in s.words]})
        print(f"  [{s.start:6.2f}-{s.end:6.2f}] {s.text}", flush=True)
    (VOICE / "transcript.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
