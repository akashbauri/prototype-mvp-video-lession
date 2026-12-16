import subprocess
import json
from pathlib import Path


def build_video(folder, clips, burn=True, music=False, hd=True):
    # Work with generated basenames so filter syntax never sees user paths.
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-v",
        "error",
        "-y",
        "-filter_complex_threads",
        "2",
    ]
    size = "1920:1080" if hd else "1280:720"
    filters = []
    pairs = []
    for i, (visual, audio, frames, motion) in enumerate(clips):
        seconds = frames / 24
        cmd += ["-threads", "1", "-i", visual.name]
        if audio:
            cmd += ["-i", audio.name]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        if visual.suffix == ".mp4":
            effect = "fps=24,tpad=stop_mode=clone:stop_duration=0.1"
        else:
            zoom = {
                "still": "1",
                "fade": "1",
                "camera_pull": f"1.07-0.07*on/{frames}",
                "slide": "1.06",
                "pan": "1.06",
            }.get(motion, f"1+0.07*on/{frames}")
            x = {
                "slide": f"(iw-iw/zoom)*on/{frames}",
                "pan": f"(iw-iw/zoom)*(1-on/{frames})",
            }.get(motion, "(iw-iw/zoom)/2")
            effect = f"zoompan=z='{zoom}':x='{x}':y='(ih-ih/zoom)/2':d={frames}:s=1280x720:fps=24"
            if motion == "fade":
                effect += ",fade=in:0:8"
        filters.append(
            f"[{2*i}:v]{effect},scale={size},setsar=1,format=yuv420p,fade=t=in:d=0.20:color=white,trim=end_frame={frames},setpts=PTS-STARTPTS[v{i}]"
        )
        filters.append(
            f"[{2*i+1}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=end_sample={frames*2000},asetpts=PTS-STARTPTS[a{i}]"
        )
        pairs.append(f"[v{i}][a{i}]")
    filters.append("".join(pairs) + f"concat=n={len(clips)}:v=1:a=1[joined][sound]")
    total_frames = sum(c[2] for c in clips)
    filters.append(
        f"[joined]fps=24,tpad=stop_mode=clone:stop_duration=0.2,trim=end_frame={total_frames},setpts=N/(24*TB)[video]"
    )
    if burn:
        filters.append(
            "[video]subtitles=lesson.srt:force_style='FontSize=15,Outline=1,MarginV=14'[out]"
        )
    if music:
        filters.append("aevalsrc=0.002*sin(440*PI*t)+0.001*sin(660*PI*t):s=48000[bed]")
        filters.append("[sound][bed]amix=inputs=2:duration=first:normalize=0[mix]")
    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[out]" if burn else "[video]",
        "-map",
        "[mix]" if music else "[sound]",
        "-r",
        "24",
        "-fps_mode",
        "cfr",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "superfast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "lesson.mp4",
    ]
    result = subprocess.run(
        cmd, cwd=folder, capture_output=True, text=True, timeout=1800
    )
    if result.returncode:
        raise RuntimeError(
            "FFmpeg failed. Check libx264 and subtitle support. " + result.stderr[-350:]
        )
    info = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", "lesson.mp4"],
            cwd=folder,
            timeout=15,
        )
    )
    expected = sum(c[2] for c in clips) / 24
    for kind in ("video", "audio"):
        if not any(
            s["codec_type"] == kind
            and abs(float(s.get("duration", 0)) - expected) < 0.025
            for s in info["streams"]
        ):
            raise RuntimeError("Incomplete " + kind + " stream. Please retry.")
    return (Path(folder) / "lesson.mp4").read_bytes()
