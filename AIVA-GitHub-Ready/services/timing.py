"""Measure once per session. Keep audio out of shared caches and exported scripts."""

from tempfile import TemporaryDirectory
from pathlib import Path
import shutil, subprocess, wave
from services.local_voice import speak
from services.tts_service import generate_voice


def preflight():
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        raise RuntimeError(
            "Missing "
            + ", ".join(missing)
            + ". Put packages.txt beside app.py in the GitHub root, then reboot Streamlit."
        )


class OnlineSpeechError(RuntimeError):
    """The online voice produced no usable recording."""


def with_voice_fallback(voice, job, notify):
    # Retry the entire measurement pass so every scene uses one voice.
    try:
        return job(voice), voice
    except OnlineSpeechError:
        if voice not in ("Male Teacher", "Female Teacher"):
            raise
        notify(
            "Online speech unavailable. Switching the whole lesson to offline narration."
        )
        return job("Offline voice"), "Offline voice"


def measure(scene, language, voice, rate, cache):
    if not scene["narration"].strip():
        raise ValueError("Enter narration for every scene.")
    if voice != "Captions only":
        preflight()
    try:
        return _measure(scene, language, voice, rate, cache)
    except (
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
        OSError,
        wave.Error,
        EOFError,
    ) as exc:
        if voice in ("Male Teacher", "Female Teacher"):
            raise OnlineSpeechError("Online speech unavailable.") from exc
        if voice == "Offline voice":
            raise RuntimeError(
                "Offline speech failed. Check that ffmpeg and espeak-ng are installed via packages.txt in the repository root, or select Captions only."
            ) from exc
        raise


def _measure(scene, language, voice, rate, cache):
    text = scene["narration"]
    key = (text, language, voice, rate)
    if key not in cache:
        if voice == "Captions only":
            return b"", max(3, len(text.split()) * 60 / 130), []
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            if voice == "Offline voice":
                file, _, parts = speak(text, language, folder, 1, rate)
            else:
                file, _ = generate_voice(
                    text, language, folder / "voice.mp3", voice, rate
                )
                parts = []
            pcm = folder / "audio.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(file),
                    "-ar",
                    "24000",
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(pcm),
                ],
                check=True,
                timeout=45,
            )
            with wave.open(str(pcm), "rb") as stream:
                seconds = stream.getnframes() / stream.getframerate()
            if seconds < 0.1:
                raise ValueError("No audible duration. Check the narration.")
            if len(cache) >= 40:
                cache.pop(next(iter(cache)))
            cache[key] = (pcm.read_bytes(), seconds, parts)
    return cache[key]


def allocate(times, target):
    # Round cumulative boundaries to avoid accumulating rounding errors.
    total = sum(times)
    ratio = total / target
    if not 0.90 <= ratio <= 1.10:
        raise ValueError(
            f"Measured {total:.1f}s for {target}s. "
            + (
                "Add content or enable web expansion."
                if ratio < 1
                else "Choose a longer duration or adjust speech speed. No text was cut."
            )
        )
    boundaries = [round(sum(times[:j]) * 24 / ratio) for j in range(len(times) + 1)]
    return [b - a for a, b in zip(boundaries, boundaries[1:])]


def fit(track, frames, folder, index):
    data, seconds, segments = track
    if not data:
        return None, []
    length = frames / 24
    source = folder / f"voice-{index}.wav"
    source.write_bytes(data)
    out = folder / f"fit-{index}.wav"
    # Small end margin compensates for atempo's overlap windows. Never trim speech.
    for margin in (0.04, 0.11, 0.18):
        tempo = seconds / max(0.1, length - min(margin, length * 0.04))
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(source),
                "-af",
                f"atempo={tempo:.9f}",
                str(out),
            ],
            check=True,
            timeout=45,
        )
        with wave.open(str(out), "rb") as wav:
            end = wav.getnframes() / wav.getframerate()
        if end <= length:
            return out, [(sentence, d * length / seconds) for sentence, d in segments]
    raise RuntimeError(
        "Could not fit speech without cutting a word. Change speech speed and prepare again."
    )
