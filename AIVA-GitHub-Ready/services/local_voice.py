from pathlib import Path
import re, subprocess, shutil, wave
from services.tts_service import get_audio_duration


def speak(text, language, folder, n, rate):
    file = folder / f"{n}.wav"
    if language != "English" or shutil.which("espeak-ng") and not has_flite():
        if not shutil.which("espeak-ng"):
            raise RuntimeError(
                "Install espeak-ng for local speech or choose captions only."
            )
        cmd = [
            "espeak-ng",
            "-v",
            {"English": "en", "Hindi": "hi", "Bengali": "bn"}[language],
            "-s",
            str(round(132 * (1 + rate / 100))),
            "-w",
            str(file),
            "--stdin",
        ]
        subprocess.run(cmd, input=text.encode(), check=True, timeout=90)
        return file, get_audio_duration(file), []
    if not has_flite():
        raise RuntimeError("Install FFmpeg with Flite or espeak-ng for offline voice.")
    segments = []
    # Synthesize short phrases individually so their measured boundaries can anchor captions.
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    with wave.open(str(file), "wb") as dest:
        for i, sentence in enumerate(sentences):
            (folder / "phrase.txt").write_text(sentence, encoding="utf-8")
            data = subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "flite=textfile=phrase.txt:voice=slt",
                    "-af",
                    f"atempo={.89*(1+rate/100)},apad=pad_dur=0.30",
                    "-ac",
                    "1",
                    "-ar",
                    "24000",
                    "-f",
                    "s16le",
                    "-",
                ],
                cwd=folder,
                timeout=30,
            )
            if not i:
                dest.setparams((1, 2, 24000, 0, "NONE", "NONE"))
            dest.writeframes(data)
            segments.append((sentence, len(data) / 48000))
    return file, get_audio_duration(file), segments


def has_flite():
    return b" flite " in subprocess.check_output(
        ["ffmpeg", "-hide_banner", "-filters"], timeout=10
    )
