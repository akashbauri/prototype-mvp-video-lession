"""
Online teacher narration with natural pauses,
male and female voices, and automatic retries.
"""

import asyncio
import math
import re
import subprocess

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


# ============================================================
# FEMALE TEACHER VOICES
# ============================================================

VOICE_MAP = {
    "English": "en-IN-NeerjaNeural",
    "Hindi": "hi-IN-SwaraNeural",
    "Bengali": "bn-IN-TanishaaNeural",
}


# ============================================================
# MALE TEACHER VOICES
# ============================================================

MALE_VOICE_MAP = {
    "English": "en-IN-PrabhatNeural",
    "Hindi": "hi-IN-MadhurNeural",
    "Bengali": "bn-IN-BashkarNeural",
}


# ============================================================
# AUDIO SETTINGS
# ============================================================

SAMPLE_RATE = 24000

SENTENCE_PAUSE = 0.45

QUESTION_PAUSE = 1.4

MAX_RETRIES = 2

TIMEOUT = 16


# ============================================================
# GENERATE ONLINE SPEECH
# ============================================================

async def save_tts(
    text: str,
    voice: str,
    rate: int,
    output_path,
) -> None:

    import edge_tts

    speaker = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=f"{rate:+d}%",
    )

    await speaker.save(
        str(output_path)
    )


# ============================================================
# GET ACTUAL AUDIO DURATION
# ============================================================

def get_audio_duration(
    audio_path: Path,
) -> float:

    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=15,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "FFprobe could not read the recording."
        )

    try:
        seconds = float(
            result.stdout.strip()
        )

    except ValueError as exc:
        raise RuntimeError(
            "Invalid recording duration."
        ) from exc

    if not math.isfinite(seconds) or seconds <= 0:
        raise RuntimeError(
            "Empty recording."
        )

    return seconds


# ============================================================
# IMPROVE MATHEMATICAL PRONUNCIATION
# ============================================================

def _pronounce(text, language):

    if language != "English":
        return text

    fractions = {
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
        lambda match: fractions.get(
            match[0],
            match[0]
        ),
        text,
    )


# ============================================================
# INTELLIGENT SENTENCE SPLITTING
# ============================================================

def _phrases(text):

    pending = ""

    for part in re.split(
        r"(?<=[.!?।॥])\s+",
        text.strip()
    ):

        pending += part

        # Avoid splitting common abbreviations

        if re.search(
            r"\b(?:Dr|Mr|Mrs|Ms|Prof|e\.g|i\.e)\.$",
            pending,
            re.I,
        ):
            pending += " "
            continue

        yield pending

        pending = ""

    if pending.strip():
        yield pending.strip()


# ============================================================
# RECORD SPEECH WITH NATURAL PAUSES
# ============================================================

async def _record(
    text,
    language,
    voice,
    rate,
    folder,
):

    audio = bytearray()

    phrase = folder / "phrase.mp3"

    for sentence in _phrases(text):

        spoken = _pronounce(
            sentence,
            language
        )

        # Retry failed speech requests

        for attempt in range(MAX_RETRIES):

            phrase.unlink(
                missing_ok=True
            )

            try:

                await asyncio.wait_for(
                    save_tts(
                        spoken,
                        voice,
                        rate,
                        phrase
                    ),
                    timeout=TIMEOUT,
                )

                # Convert speech to consistent PCM audio

                pcm = subprocess.check_output(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-i",
                        str(phrase),
                        "-ac",
                        "1",
                        "-ar",
                        str(SAMPLE_RATE),
                        "-f",
                        "s16le",
                        "-",
                    ],
                    timeout=20,
                )

                if not pcm:
                    raise RuntimeError(
                        "Empty audio."
                    )

                break

            except Exception as exc:

                if attempt == MAX_RETRIES - 1:
                    raise RuntimeError(
                        "Online narration failed."
                    ) from exc

                await asyncio.sleep(
                    1 + attempt
                )

        audio.extend(pcm)

        # Give students time to understand the explanation

        pause = (
            QUESTION_PAUSE
            if sentence.endswith("?")
            else SENTENCE_PAUSE
        )

        # Insert natural silence

        audio.extend(
            bytes(
                2 * round(
                    SAMPLE_RATE * pause
                )
            )
        )

    return audio


# ============================================================
# MAIN VOICE GENERATION FUNCTION
# ============================================================

def generate_voice(
    text: str,
    language: str,
    output_path: Path,
    voice_style="Female Teacher",
    speech_rate=0,
) -> tuple[Path, float]:

    # Validate narration

    if not text.strip():
        raise ValueError(
            "Narration text is empty."
        )

    # Select teacher voice

    maps = {
        "Female Teacher": VOICE_MAP,
        "Male Teacher": MALE_VOICE_MAP,
    }

    if (
        voice_style not in maps
        or language not in VOICE_MAP
    ):
        raise ValueError(
            "Unsupported teacher voice or language."
        )

    voice = maps[voice_style][language]

    # Default normal speech speed

    rate = max(
        -15,
        min(
            15,
            round(float(speech_rate))
        )
    )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Automatic temporary file cleanup

    with TemporaryDirectory(
        dir=output_path.parent
    ) as tmp:

        folder = Path(tmp)

        def run():

            return asyncio.run(
                _record(
                    text,
                    language,
                    voice,
                    rate,
                    folder
                )
            )

        # Streamlit-compatible asynchronous execution

        try:

            asyncio.get_running_loop()

        except RuntimeError:

            pcm = run()

        else:

            with ThreadPoolExecutor(
                max_workers=1
            ) as pool:

                pcm = pool.submit(
                    run
                ).result()

        # Export audio without increasing playback speed

        draft = folder / "complete.mp3"

        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "s16le",
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "128k",
                str(draft),
            ],
            input=pcm,
            check=True,
            timeout=45,
        )

        # Verify generated audio

        duration = get_audio_duration(
            draft
        )

        # Save verified audio

        draft.replace(
            output_path
        )

    return output_path, duration
