from pathlib import Path
from tempfile import TemporaryDirectory
import math, shutil, re
from PIL import Image, ImageDraw, ImageFont
from services.video_service import build_video
from services.timeline import captions
from services.timing import preflight, measure, allocate, fit
from services.motion import animate, TYPES

MIN_SECONDS = 120
from services.animation_service import create_animation_video
from services.tts_service import generate_voice
from services.image_service import generate_scene_image
from config.settings import HF_TOKEN


def script_plan(source):
    parts = re.split(r"\n\s*\n", source.strip())
    if not source.strip() or len(parts) > 16 or any(len(p) > 1000 for p in parts):
        raise ValueError("Use 1–16 paragraphs, each up to 1,000 characters.")
    return [
        dict(
            narration=p.strip(),
            on_screen_text=" ".join(p.split()[:7])[:80],
            visual_type="animated_text",
        )
        for p in parts
    ]


def card(path, title, n, total):
    image = Image.new("RGB", (1280, 720), "#0c1c34")
    d = ImageDraw.Draw(image)
    for r in (380, 320, 260, 200, 140):
        d.ellipse((1260 - r, 90 - r, 1260 + r, 90 + r), outline="#204362", width=3)
    d.rounded_rectangle((90, 102, 165, 109), 4, fill="#54ddc7")
    d.text(
        (90, 135),
        f"LESSON    /    {n:02}   OF   {total:02}",
        font=ImageFont.truetype("DejaVuSans.ttf", 24),
        fill="#70e2ce",
    )
    script = (
        "Devanagari"
        if re.search("[\u0900-\u097f]", title)
        else "Bengali" if re.search("[\u0980-\u09ff]", title) else ""
    )
    for size in range(64, 19, -2):
        try:
            font = ImageFont.truetype(f"NotoSans{script}-Bold.ttf", size)
        except OSError:
            if script:
                raise RuntimeError(
                    "Install Noto Sans " + script + " fonts to render this lesson."
                )
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", size)
        lines = [""]
        for word in title.split():
            candidate = (lines[-1] + " " + word).strip()
            if font.getlength(candidate) > 1080:
                lines.append(word)
            else:
                lines[-1] = candidate
        if len(lines) <= 3 and max(map(font.getlength, lines)) <= 1080:
            break
    else:
        raise ValueError("Shorten the heading in scene " + str(n))
    d.multiline_text((90, 225), "\n".join(lines), font=font, fill="white", spacing=14)
    for i in range(total):
        x = 90 + i * 1100 / total
        d.rectangle(
            (x, 520, x + 1100 / total - 10, 525), fill="#54ddc7" if i < n else "#34516b"
        )
    image.save(path)


def render(
    scenes,
    language="English",
    voice="Captions only",
    rate=0,
    mode="Lesson cards",
    burn=True,
    music=False,
    progress=lambda *args: None,
    hd=True,
    target=None,
    cache=None,
):
    preflight()
    if cache is None:
        cache = {}
    if target is not None and target not in (120, 180, 240, 300):
        raise ValueError("Choose 2, 3, 4 or 5 minutes.")
    if not 1 <= len(scenes) <= 16 or any(
        not s["narration"].strip() or len(s["narration"]) > 1000 for s in scenes
    ):
        raise ValueError("Each scene needs 1–1,000 characters of narration.")
    clips = []
    report = []
    with TemporaryDirectory(prefix="lesson_") as tmp:
        folder = Path(tmp)
        tracks = []
        segments = []
        recordings = [measure(s, language, voice, rate, cache) for s in scenes]
        times = [item[1] for item in recordings]
        if target is None:
            if sum(times) < MIN_SECONDS or sum(times) > 300:
                raise ValueError("Choose 2 to 5 minutes.")
            counts = [math.ceil(t * 24) for t in times]
        else:
            counts = allocate(times, target)
        for n, (recording, frames) in enumerate(zip(recordings, counts), 1):
            progress(0.25 * n / len(scenes), f"Timing scene {n}")
            audio, parts = (
                fit(recording, frames, folder, n) if target else (None, recording[2])
            )
            if target is None and recording[0]:
                audio = folder / f"{n}.wav"
                audio.write_bytes(recording[0])
            tracks.append((audio, frames))
            segments.append(parts)
        for n, (s, (audio, frames)) in enumerate(zip(scenes, tracks), 1):
            progress(
                0.25 + 0.55 * (n - 1) / len(scenes),
                f"Animating scene {n} of {len(scenes)}",
            )
            text = s["narration"]
            title = s["on_screen_text"].strip() or " ".join(text.split()[:7])[:80]
            kind = s.get("visual_type")
            path = folder / f"{n}.png"
            motion = "still"
            label = "Lesson card"

            def valid(items, limit):
                return (
                    isinstance(items, list)
                    and 1 <= len(items) <= 4
                    and all(
                        isinstance(x, str)
                        and x.strip()
                        and len(x) <= limit
                        and x.isascii()
                        for x in items
                    )
                )

            supported = (
                kind in ("physics", "chemistry", "aiva")
                or (kind == "formula" and valid([s.get("formula")], 22))
                or (
                    kind == "diagram"
                    and title.isascii()
                    and len(title) <= 40
                    and valid(s.get("nodes"), 12)
                )
                or (kind == "equation" and valid(s.get("steps"), 38))
            )
            if mode in ("Smart automatic", "Animation only") and (
                kind in TYPES
                or kind == "animated_text"
                or (
                    not supported
                    and (mode == "Animation only" or kind != "ai_image" or not HF_TOKEN)
                )
            ):
                kind = kind if kind in TYPES else "ideas"
                path = path.with_suffix(".mp4")
                animate(dict(s, visual_type=kind), n, len(scenes), frames, path)
                label = TYPES[kind]
            elif mode in ("Smart automatic", "Animation only") and supported:
                path = path.with_suffix(".mp4")
                create_animation_video(
                    kind,
                    path,
                    frames / 24,
                    title=title,
                    formula=s.get("formula"),
                    nodes=s.get("nodes"),
                    steps=s.get("steps"),
                )
                label = kind.capitalize()
            elif mode == "Animation only":
                path = path.with_suffix(".mp4")
                create_animation_video("aiva", path, frames / 24)
                label = "AIVA"
            elif HF_TOKEN and (
                mode == "AI images"
                or (mode == "Smart automatic" and kind == "ai_image")
            ):
                _, ok = generate_scene_image(
                    s.get("image_prompt") or text, title, title, n, path
                )
                if ok:
                    label = "AI image"
                    motion = s.get("animation", "zoom")
                else:
                    card(path, title, n, len(scenes))
                    label = "Lesson card (image request failed)"
            else:
                card(path, title, n, len(scenes))
            clips.append((path, audio, frames, motion))
            report.append(
                {"Scene": n, "Visual": label, "Seconds": round(frames / 24, 2)}
            )
        progress(0.85, "Encoding and checking MP4")
        srt = captions(scenes, clips, segments, folder / "lesson.srt")
        return (
            build_video(folder, clips, burn or voice == "Captions only", music, hd),
            srt.read_bytes(),
            report,
        )
