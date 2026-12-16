import asyncio
import subprocess
from pathlib import Path

VOICE_MAP = {
    "English": "en-IN-NeerjaNeural",
    "Hindi": "hi-IN-SwaraNeural",
    "Bengali": "bn-IN-TanishaaNeural",
}


async def save_tts(
    text: str,
    voice: str,
    rate: int,
    output_path: str,
) -> None:

    import edge_tts

    communicator = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=f"{rate:+d}%",
    )

    await communicator.save(output_path)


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
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=15,
    )

    if result.returncode != 0:

        raise RuntimeError("Could not determine audio duration.\n" + result.stderr)

    try:

        return float(result.stdout.strip())

    except ValueError as exc:

        raise RuntimeError("FFprobe returned an invalid audio duration.") from exc


def generate_voice(
    text: str,
    language: str,
    output_path: Path,
    voice_style="Female Teacher",
    speech_rate=0,
) -> tuple[Path, float]:

    if not text.strip():

        raise ValueError("Narration text is empty.")

    import time
    import math

    male = {
        "English": "en-IN-PrabhatNeural",
        "Hindi": "hi-IN-MadhurNeural",
        "Bengali": "bn-IN-BashkarNeural",
    }
    voice = (male if voice_style == "Male Teacher" else VOICE_MAP)[language]

    async def speak():
        await asyncio.wait_for(save_tts(text, voice, speech_rate, str(output_path)), 16)

    for attempt in range(2):
        try:
            asyncio.run(speak())
            duration = get_audio_duration(output_path)
            if math.isfinite(duration) and duration > 0:
                return output_path, duration
        except Exception:
            if attempt == 1:
                break
        output_path.unlink(missing_ok=True)
        time.sleep(1 + attempt)
    raise RuntimeError(
        "Speech unavailable. Check your connection or choose captions only."
    )
