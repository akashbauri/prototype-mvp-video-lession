from pathlib import Path
from tempfile import TemporaryDirectory
import math, re, subprocess
from PIL import Image, ImageDraw, ImageFont
from services.video_service import build_video
from services.subtitle_service import srt_time, split_text
from services.timing import preflight, measure, allocate
from services.motion import animate, TYPES

from services.animation_service import create_animation_video
from services.image_service import generate_scene_image
from config.settings import HF_TOKEN


FPS = 24
MIN_SECONDS = 120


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


def write_captions(path, scenes, recordings, counts):
    """Anchor cues to frame boundaries and keep added pauses free of speech."""
    blocks = []
    frame = 0
    for scene, (audio, seconds, parts), frames in zip(
        scenes, recordings, counts, strict=True
    ):
        start = frame / FPS
        frame += frames
        end = start + seconds if audio else frame / FPS
        text = scene["narration"]
        # Only use measured sentence boundaries if they preserve the script.
        if not parts or (
            " ".join(" ".join(t for t, _ in parts).split()) != " ".join(text.split())
            or any(not math.isfinite(d) or d <= 0 for _, d in parts)
            or abs(sum(d for _, d in parts) - seconds) > 0.05
        ):
            parts = [(text, end - start)]
        for i, (line, duration) in enumerate(parts):
            stop = end if i == len(parts) - 1 else min(end, start + duration)
            chunks = split_text(line, max_words=9)
            weights = [len(c.split()) for c in chunks]
            total = sum(weights)
            elapsed = 0
            cursor = start
            for chunk, weight in zip(chunks, weights):
                elapsed += weight
                until = start + (stop - start) * elapsed / total
                blocks.append(
                    f"{len(blocks)+1}\n{srt_time(cursor)} --> {srt_time(until)}\n{chunk}\n"
                )
                cursor = until
            start = stop
    if not blocks:
        raise ValueError("No readable subtitles were generated.")
    path.write_text("\n".join(blocks), encoding="utf-8")
    return path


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
    if cache is None:
        cache = {}
    if target is not None and target not in (120, 180, 240, 300):
        raise ValueError("Choose 2, 3, 4 or 5 minutes.")
    if not 1 <= len(scenes) <= 16 or any(
        not isinstance(s, dict) or not isinstance(s.get("narration"), str)
        or not s["narration"].strip() or len(s["narration"]) > 1000 for s in scenes
    ):
        raise ValueError("Each scene needs 1–1,000 characters of narration.")
    preflight()
    clips, report, recordings = [], [], []
    for n, scene in enumerate(scenes, 1):
        progress(0.24 * (n - 1) / len(scenes), f"Measuring scene {n} of {len(scenes)}")
        track = measure(scene, language, voice, rate, cache)
        if voice != "Captions only" and not track[0]:
            raise RuntimeError(f"Missing narration in scene {n}. Prepare scenes again.")
        recordings.append(track)

    times = [item[1] for item in recordings]
    if any(not math.isfinite(t) or t <= 0 for t in times):
        raise ValueError("Each scene needs a valid duration.")
    required = [math.ceil(t * FPS) for t in times]
    if target is None:
        counts = required
        if not MIN_SECONDS * FPS <= sum(counts) <= 300 * FPS:
            raise ValueError("Choose 2 to 5 minutes.")
    else:
        counts = allocate(times, target)
        if len(counts) != len(times) or sum(counts) != target * FPS:
            raise ValueError("Scene lengths do not match the requested duration.")
        if any(n < needed for n, needed in zip(counts, required)):
            raise ValueError("Choose a longer lesson to keep natural speech speed.")

    with TemporaryDirectory(prefix="lesson_") as tmp:
        folder = Path(tmp)
        tracks = []
        for n, (recording, frames) in enumerate(zip(recordings, counts), 1):
            # Keep the original PCM recording. build_video pads the remaining frames.
            audio = None
            if recording[0]:
                audio = folder / f"voice-{n}.wav"
                audio.write_bytes(recording[0])
            tracks.append((audio, frames))
        srt = write_captions(folder / "lesson.srt", scenes, recordings, counts)
        for n, (s, (audio, frames)) in enumerate(zip(scenes, tracks), 1):
            progress(
                0.25 + 0.55 * (n - 1) / len(scenes),
                f"Animating scene {n} of {len(scenes)}",
            )
            text = s["narration"]
            title = str(s.get("on_screen_text") or "").strip() or " ".join(text.split()[:7])[:80]
            kind = str(s.get("visual_type") or "animated_text")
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
            try:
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
                if not path.is_file() or not path.stat().st_size:
                    raise RuntimeError("Empty visual output")
            except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
                if mode == "Animation only":
                    raise RuntimeError(f"Scene {n} animation failed. {exc}") from exc
                path = folder / f"fallback-{n}.png"
                card(path, title, n, len(scenes))
                motion = "still"
                label = f"Lesson card ({type(exc).__name__} fallback)"
            clips.append((path, audio, frames, motion))
            report.append(
                {
                    "Scene": n,
                    "Visual": label,
                    "Seconds": round(frames / FPS, 2),
                    "Content (s)": round(times[n-1], 2),
                    "Extra pause (s)": round(frames / FPS - times[n-1], 2),
                }
            )
        progress(0.85, "Encoding and checking MP4")
        video = build_video(folder, clips, burn or voice == "Captions only", music, hd)
        progress(1.0, "Video ready")
        return video, srt.read_bytes(), report
