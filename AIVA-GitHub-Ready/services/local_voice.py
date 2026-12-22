"""Offline lesson narration with measured sentence timings."""

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import shutil
import subprocess
import wave


@lru_cache(maxsize=1)
def has_flite():

    if not shutil.which("ffmpeg"):
        return False

    filters = subprocess.check_output(
        ["ffmpeg", "-hide_banner", "-filters"],
        timeout=10
    )

    return b" flite " in filters


def spoken_text(sentence, language):
    """Improve pronunciation without changing subtitles."""

    if language != "English":
        return sentence

    names = {
        "1/2": "one half",
        "1/3": "one third",
        "2/3": "two thirds",
        "1/4": "one quarter",
        "2/4": "two quarters",
        "3/4": "three quarters",
        "4/6": "four sixths",
        "5/8": "five eighths",
    }

    return re.sub(
        r"(?<![\w/])\d+/\d+(?![\w/])",
        lambda m: names.get(m.group(), m.group()),
        sentence,
    )


def speak(text, language, folder, n, rate):

    voices = {
        "English": "en",
        "Hindi": "hi",
        "Bengali": "bn"
    }

    if language not in voices or not text.strip():
        raise ValueError(
            "Select a supported language and enter narration."
        )

    folder = Path(folder)

    folder.mkdir(
        parents=True,
        exist_ok=True
    )

    output = folder / f"{n}.wav"

    use_flite = (
        language == "English"
        and has_flite()
    )

    if not use_flite and not shutil.which("espeak-ng"):
        raise RuntimeError(
            "Install espeak-ng for offline narration."
        )

    # Controlled educational speech speed
    speed = 1 + max(
        -15,
        min(15, float(rate))
    ) / 100

    # Support English, Hindi and Bengali punctuation
    sentences = re.split(
        r"(?<=[.!?।॥])\s+",
        text.strip()
    )

    segments = []

    with TemporaryDirectory(dir=folder) as tmp, \
            wave.open(str(output), "wb") as dest:

        # 24 kHz mono audio
        dest.setparams(
            (1, 2, 24000, 0, "NONE", "NONE")
        )

        for sentence in sentences:

            spoken = spoken_text(
                sentence,
                language
            )

            cmd = [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error"
            ]

            # English narration
            if use_flite:

                Path(tmp, "phrase.txt").write_text(
                    spoken,
                    encoding="utf-8"
                )

                cmd += [
                    "-f",
                    "lavfi",
                    "-i",
                    "flite=textfile=phrase.txt:voice=slt",
                    "-af",
                    f"atempo={0.82 * speed:.4f}",
                ]

            # Hindi, Bengali and English fallback
            else:

                subprocess.run(
                    [
                        "espeak-ng",
                        "-v",
                        voices[language],
                        "-s",
                        str(round(112 * speed)),
                        "-w",
                        "phrase.wav",
                        "--stdin",
                    ],
                    input=spoken.encode("utf-8"),
                    cwd=tmp,
                    check=True,
                    timeout=60,
                )

                cmd += [
                    "-i",
                    "phrase.wav"
                ]

            # Convert speech to consistent audio format
            data = subprocess.check_output(
                cmd + [
                    "-ac",
                    "1",
                    "-ar",
                    "24000",
                    "-f",
                    "s16le",
                    "-"
                ],
                cwd=tmp,
                timeout=45,
            )

            if not data:
                raise RuntimeError(
                    "The speech engine returned empty audio."
                )

            # Give students time to understand questions
            pause = (
                1.6
                if sentence.endswith("?")
                else 0.65
            )

            # Add natural silence after each sentence
            frames = data + bytes(
                2 * round(24000 * pause)
            )

            dest.writeframes(frames)

            # Store actual sentence duration for subtitles
            segments.append(
                (
                    sentence,
                    len(frames) / 48000
                )
            )

        duration = (
            dest.getnframes() / 24000
        )

    return output, duration, segments
