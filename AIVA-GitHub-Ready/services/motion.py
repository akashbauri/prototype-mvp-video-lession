import math, re, subprocess
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

TYPES = {
    "circle": "Fraction wheel",
    "strip": "Fraction bar",
    "line": "Number line",
    "compare": "Equivalent fractions",
    "quiz": "Guess the fraction",
    "ideas": "Guided explanation",
    "reveal": "Question and answer",
    "flow": "Process steps",
}
ink = "#112C45"
blue = "#1B5AC7"
teal = "#17B49A"
pale = "#DCE9EA"
orange = "#FFAA57"


@lru_cache(120)
def font(size, script=""):
    try:
        return ImageFont.truetype(f"NotoSans{script}-Bold.ttf", size)
    except OSError:
        if script:
            raise RuntimeError("Install Noto Sans " + script)
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)


def block(d, text, box, size, color=ink, center=False):
    x, y, w, h = box
    script = (
        "Devanagari"
        if re.search("[\u0900-\u097f]", text)
        else "Bengali" if re.search("[\u0980-\u09ff]", text) else ""
    )
    for z in range(size, 15, -3):
        f = font(z, script)
        lines = [""]
        for word in text.split():
            trial = (lines[-1] + " " + word).strip()
            if f.getlength(trial) > w:
                lines.append(word)
            else:
                lines[-1] = trial
        label = "\n".join(lines)
        bounds = d.multiline_textbbox((0, 0), label, font=f, spacing=6)
        if bounds[2] <= w and bounds[3] <= h:
            break
    else:
        raise ValueError("Shorten the heading or visual text.")
    d.multiline_text(
        (x + (w - bounds[2]) / 2 if center else x, y + (h - bounds[3]) / 2),
        label,
        font=f,
        fill=color,
        spacing=6,
        align="center" if center else "left",
    )


def ease(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def painter(s, n, total):
    kind = s["visual_type"]
    a, b = s.get("numerator", 1), s.get("denominator", 2)
    if not 1 <= a <= b <= 12:
        raise ValueError(
            "Use a fraction from 1/12 to one whole with denominator up to 12."
        )
    base = Image.new("RGB", (1920, 1080), "#F6F6EE")
    d = ImageDraw.Draw(base)
    d.rectangle((0, 860, 1920, 1080), ink)
    d.rounded_rectangle((80, 62, 144, 126), 18, blue)
    d.polygon([(105, 78), (105, 110), (129, 94)], "white")
    d.text((166, 68), "AIVA   /   LESSON STUDIO", font=font(33), fill=ink)
    d.text((1820, 91), f"{n:02}   /   {total:02}", font=font(35), fill=ink, anchor="rm")
    d.rounded_rectangle((756, 167, 1834, 793), 50, "white")
    block(
        d,
        s["on_screen_text"] or " ".join(s["narration"].split()[:6]),
        (85, 185, 615, 330),
        78,
    )
    for i in range(total):
        x = 86 + 606 * i / total
        d.rounded_rectangle(
            (x, 760, x + 606 / total - 9, 770), 5, blue if i < n else "#CBD9DA"
        )
    items = (
        s.get("points")
        or [
            " ".join(t.split()[:12]) + ("…" if len(t.split()) > 12 else "")
            for t in re.split(r"(?<=[.!?।])\s+", s["narration"].strip())
        ][:3]
    )
    if kind == "reveal" and not s.get("points"):
        raise ValueError("Write an answer in the visual text field.")
    if kind in ("ideas", "flow", "reveal"):
        items = items[:3]
        tiles = []
        for i, item in enumerate(items):
            tile = Image.new("RGB", (950, 158), "white")
            td = ImageDraw.Draw(tile)
            td.rounded_rectangle(
                (0, 0, 949, 157), 30, ["#E4EDF9", "#D9F5EA", "#FFF0D9"][i]
            )
            td.text(
                (74, 76), str(i + 1).zfill(2), font=font(40), fill=blue, anchor="mm"
            )
            block(td, item, (145, 5, 765, 144), 42)
            tiles.append(tile)

    def frame(t):
        im = base.copy()
        d = ImageDraw.Draw(im)
        d.rectangle((0, 855, 1920 * t, 862), teal)
        p = ease((t - 0.05) / 0.39)
        if kind in ("ideas", "flow", "reveal"):
            for j, tile in enumerate(tiles):
                u = ease(
                    (
                        t
                        - (0.46 if kind == "reveal" else 0.02)
                        - j * (0.42 if kind == "reveal" else 0.76) / len(tiles)
                    )
                    / 0.07
                )
                y = 480 - len(tiles) * 96 + 16 + j * 192
                if u:
                    if kind == "flow" and j:
                        d.polygon([(1276, y - 29), (1314, y - 29), (1295, y - 5)], teal)
                    im.paste(tile, (820 + int(38 * (1 - u)), y))
                elif kind == "reveal" and j == 0:
                    d.text(
                        (1295, 470),
                        str(math.ceil((0.46 - t) * 10)),
                        font=font(144),
                        fill=blue,
                        anchor="mm",
                    )
            d.ellipse((91, 586, 135, 630), teal)
            d.line((153, 608, 153 + 470 * t, 608), blue, 10)
        else:
            if kind != "quiz" or t > 0.65:
                d.text(
                    (90, 600),
                    f"{a} / {b}"
                    + (f"   =   {2*a} / {2*b}" if kind == "compare" else ""),
                    font=font(62 if kind == "compare" else 92),
                    fill=blue,
                    anchor="lm",
                )
            else:
                d.text((90, 600), "? / ?", font=font(92), fill=blue, anchor="lm")

            def bar(y, m, u, col):
                for i in range(m * b):
                    x = 851 + i * 888 / (m * b)
                    w = 888 / (m * b) - 5
                    d.rounded_rectangle((x, y, x + w, y + 136), 10, pale)
                    f = min(1, max(0, m * a * u - i))
                    if f > 0:
                        d.rounded_rectangle(
                            (x, y, x + w * f, y + 136), min(10, int(w * f / 2)), col
                        )

            if kind in ("circle", "quiz"):
                box = (1040, 225, 1550, 735)
                d.ellipse(box, pale)
                if p:
                    d.pieslice(box, -90, -90 + 360 * a * p / b, teal)
                for j in range(b):
                    angle = 2 * math.pi * j / b
                    d.line(
                        (
                            1295,
                            480,
                            1295 + 255 * math.sin(angle),
                            480 - 255 * math.cos(angle),
                        ),
                        "white",
                        8,
                    )
                d.ellipse(box, outline=ink, width=5)
            elif kind == "line":
                d.line((855, 475, 1735, 475), ink, 8)
                for j in range(b + 1):
                    x = 855 + 880 * j / b
                    d.line((x, 450, x, 500), ink, 6)
                    d.text(
                        (x, 559),
                        str(j) + "/" + str(b) if 0 < j < b else str(int(j == b)),
                        font=font(32 if b <= 8 else 20),
                        anchor="mm",
                        fill=ink,
                    )
                q = min(a, t * 1.4 * a)
                x = 855 + 880 * (int(q) + ease(q % 1)) / b
                y = 420 - 106 * math.sin(math.pi * (q % 1))
                d.line((855, 475, x, 475), teal, 10)
                d.ellipse((x - 28, y - 28, x + 28, y + 28), orange, ink, 4)
            else:
                bar(285 if kind == "compare" else 414, 1, p, blue)
                if kind == "compare":
                    bar(545, 2, ease((t - 0.31) / 0.36), teal)
                    x = 851 + 888 * a / b
                    if t > 0.67:
                        d.line((x, 249, x, 719), ink, 4)
        return im

    return frame


def animate(scene, n, total, frames, path):
    paint = painter(scene, n, total)
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1920x1080",
        "-r",
        "12",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-threads",
        "3",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            for i in range((frames + 1) // 2):
                proc.stdin.write(paint(2 * i / frames).tobytes())
            proc.stdin.close()
            if proc.wait(timeout=90):
                raise RuntimeError("Motion render failed")
        finally:
            if proc.poll() is None:
                proc.kill()
