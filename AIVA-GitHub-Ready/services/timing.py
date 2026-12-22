"""Measure narration and preserve natural playback speed."""

from tempfile import TemporaryDirectory
from pathlib import Path
from math import ceil, isfinite

import shutil
import subprocess
import wave

from services.local_voice import speak
from services.tts_service import generate_voice


def preflight():

    missing = [
        tool for tool in ("ffmpeg", "ffprobe")
        if not shutil.which(tool)
    ]

    if missing:
        raise RuntimeError(
            "Missing "
            + ", ".join(missing)
            + ". Put packages.txt beside app.py in the "
            "GitHub root, then reboot Streamlit."
        )


class OnlineSpeechError(RuntimeError):
    """The online voice produced no usable recording."""


def with_voice_fallback(voice, job, notify):

    try:
        return job(voice), voice

    except OnlineSpeechError:

        if voice not in ("Male Teacher", "Female Teacher"):
            raise

        notify(
            "Online speech unavailable. Switching the "
            "whole lesson to offline narration."
        )

        return job("Offline voice"), "Offline voice"


def measure(scene, language, voice, rate, cache):

    if not scene["narration"].strip():
        raise ValueError(
            "Enter narration for every scene."
        )

    if voice != "Captions only":
        preflight()

    try:
        return _measure(
            scene,
            language,
            voice,
            rate,
            cache
        )

    except (
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
        OSError,
        wave.Error,
        EOFError,
    ) as exc:

        if voice in ("Male Teacher", "Female Teacher"):
            raise OnlineSpeechError(
                "Online speech unavailable."
            ) from exc

        if voice == "Offline voice":
            raise RuntimeError(
                "Offline speech failed. Check that ffmpeg "
                "and espeak-ng are installed via packages.txt "
                "in the repository root, or select Captions only."
            ) from exc

        raise


def _measure(scene, language, voice, rate, cache):

    text = scene["narration"]

    key = (text, language, voice, rate)

    if key not in cache:

        # Comfortable educational reading speed
        if voice == "Captions only":
            return (
                b"",
                max(3, len(text.split()) * 60 / 110),
                []
            )

        with TemporaryDirectory() as tmp:

            folder = Path(tmp)

            if voice == "Offline voice":

                file, _, parts = speak(
                    text,
                    language,
                    folder,
                    1,
                    rate
                )

            else:

                file, _ = generate_voice(
                    text,
                    language,
                    folder / "voice.mp3",
                    voice,
                    rate
                )

                parts = []

            pcm = folder / "audio.wav"

            # Convert audio without changing speech speed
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

            # Measure actual narration duration
            with wave.open(str(pcm), "rb") as stream:

                seconds = (
                    stream.getnframes()
                    / stream.getframerate()
                )

            if seconds < 0.1:
                raise ValueError(
                    "No audible duration. Check the narration."
                )

            # Limit session memory usage
            if len(cache) >= 40:
                cache.pop(next(iter(cache)))

            cache[key] = (
                pcm.read_bytes(),
                seconds,
                parts
            )

    return cache[key]


def allocate(times, target):
    """
    Allocate scene duration without accelerating speech.
    Distribute remaining time as natural pauses.
    """

    if not times or any(
        not isfinite(t) or t <= 0
        for t in times
    ):
        raise ValueError(
            "Each scene needs a positive duration."
        )

    if not isfinite(target) or target <= 0:
        raise ValueError(
            "Choose a positive target duration."
        )

    # Preserve complete narration at 24 FPS
    frames = [
        ceil(t * 24)
        for t in times
    ]

    remaining = (
        round(target * 24)
        - sum(frames)
    )

    # Never force narration to play faster
    if remaining < 0:

        raise ValueError(
            f"At normal speed this needs "
            f"{ceil(sum(frames) / 24)} seconds. "
            "Choose a longer lesson or shorten the script."
        )

    # Prevent excessive silent gaps
    if remaining > min(
        target * 24 * 0.15,
        len(frames) * 24 * 3
    ):

        raise ValueError(
            "Add an example or choose a shorter lesson."
        )

    # Distribute pauses evenly between scenes
    pause, extra = divmod(
        remaining,
        len(frames)
    )

    return [
        n + pause + int(i < extra)
        for i, n in enumerate(frames)
    ]


def fit(track, frames, folder, index):
    """
    Preserve original narration at 1.0x playback speed.
    The video renderer adds any remaining silence.
    """

    data, seconds, segments = track

    if not data:
        return None, []

    # Never cut narration
    if seconds > frames / 24:

        raise ValueError(
            "Scene too short for the full narration."
        )

    path = (
        Path(folder)
        / f"voice-{index}.wav"
    )

    # Save original audio without speed modification
    path.write_bytes(data)

    return path, segments
