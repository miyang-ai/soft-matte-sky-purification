"""Build the SMSP release images from the original publication exports.

Set SMSP_BOARDS to the directory of PNG comparison boards, SMSP_INPUTS to
the stress-set PNG directory and SMSP_RUNS to the sky-only run directory
(PNGs, *_alpha.png and *.report.json). Files are matched by SHA-256, so
export filenames can change. SMSP_FIGURES defaults to paper/figures.
SMSP_FONT can point to a bold TrueType font for the GIF.

Run with Python, NumPy, Pillow, Poppler (pdftoppm) and FFmpeg on PATH.
No original image is read back from a lossy web preview.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SLIDER = ASSETS / "slider"

BOARDS = {
    "park": "9819a6731d7e3122d83f3d63d695a145afc5188dd7bd4233c2b519cea37058eb",
    "canopy": "3662bae47d6bbe0d4481cdda7801ab78e32330b7a4eb0d9f0bb3ce3651e30a18",
    "gaps": "a015c6535528cbe99d7330fee935266169fe70c5a420b65e82e6ea97705c82e3",
}
SCENES = {
    "city": "51b03996a0e6a225b531e0128c8d797786756dbb731781f38ff28baf64bc1317",
    "lake": "d7b60bae5a161138757e9eadf042a88b5412da5f308e32d12e7e43c372ab451e",
    "cloud": "ddb11a5a169764b8490123303d2125925491cb22db1723687b542f382ae3df38",
    "bluewall": "186085fa8a6fbaf4c0fc40cb3292bba1c36e0626266fe4b6f3d46feebb777652",
    "fog": "551814579396a42ec906effbbd70d1fa72c46d38971472656e81a97a963ced42",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exports(directory, expected):
    images = {digest(p): p for p in directory.glob("*.png")}
    missing = [name for name, key in expected.items() if key not in images]
    if missing:
        raise ValueError(f"Missing original PNGs or incorrect hashes for {', '.join(missing)}")
    return {name: images[key] for name, key in expected.items()}


def runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)
    return [(int(a), int(b)) for a, b in edges if b - a >= 120]


def panels(path, name, size, count):
    """Detect the panel bounds, excluding the two exact gutter and label colors."""
    with Image.open(path) as img:
        rgb = np.asarray(img.convert("RGB"))
    frame = np.all(rgb == (18, 20, 24), axis=2) | np.all(rgb == (28, 30, 36), axis=2)
    boxes = []
    for y0, y1 in runs(frame.mean(axis=1) < 0.5):
        for x0, x1 in runs(frame[y0:y1].mean(axis=0) < 0.5):
            if (x1 - x0, y1 - y0) == size:
                # Check every pixel along the four inner edges and just outside
                # them. Full-width panels have no left or right gutter.
                border = np.r_[frame[y0, x0:x1], frame[y1 - 1, x0:x1],
                               frame[y0:y1, x0], frame[y0:y1, x1 - 1]]
                gutter = np.r_[frame[y0 - 1, x0:x1], frame[y1, x0:x1],
                               frame[y0:y1, max(x0 - 1, 0):x0].ravel(),
                               frame[y0:y1, x1:x1 + 1].ravel()]
                if border.any() or not gutter.all():
                    raise ValueError(f"Unexpected border at {name} ({x0}, {y0})")
                boxes.append((x0, y0, x1, y1))
    if len(boxes) != count:
        raise ValueError(f"{name} panel layout differs from publication")
    print(name, "verified bounds (left, top, right, bottom)", boxes)
    return [Image.fromarray(rgb[y0:y1, x0:x1]) for x0, y0, x1, y1 in boxes]


def save_jpeg(name, image):
    image.save(SLIDER / f"{name}.jpg", quality=92, subsampling=0, optimize=True, progressive=True)


def pair(name, source, result, black=None):
    if source.size != result.size:
        raise ValueError(f"{name} has mismatched panel sizes")
    if black is None:
        black = np.quantile(np.asarray(source).reshape(-1, 3), 0.42, axis=0)
    black = np.asarray(black, dtype=np.float32)
    print(name, source.size, "shared black point", black.tolist())
    stretched = []
    for variant, image in (("src", source), ("smsp", result)):
        save_jpeg(f"{name}_{variant}", image)
        pixels = (np.asarray(image) - black) / np.maximum(255 - black, 1) * 255
        view = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
        save_jpeg(f"{name}_{variant}_stretch", view)
        stretched.append(view)
    return stretched


def park_images(directory):
    boards = exports(directory, BOARDS)
    # The first two Park panels contain callouts. Only the last two are clean.
    park = panels(boards["park"], "park", (1920, 1080), 4)
    panorama = pair("park", park[2], park[3], black=(137, 150, 98))
    canopy = panels(boards["canopy"], "canopy", (1000, 700), 4)
    for label, image in zip(("input", "hard", "soft", "diff"), canopy):
        save_jpeg(f"canopy_{label}", image)
    # These four frames already share the paper's stretch. Skip the ring test.
    gaps = panels(boards["gaps"], "gaps", (700, 700), 8)
    for label, index in (("input", 0), ("soft", 1), ("density", 3), ("smsp", 4)):
        save_jpeg(f"gaps_{label}", gaps[index])
    return panorama, canopy[1:3]


def stress_images(inputs, results):
    sources = exports(inputs, SCENES)
    runs_by_id = {}
    for path in results.glob("*.report.json"):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("mode") == "sky_only":
            runs_by_id[report["input_sha256"]] = report
    for name, path in sources.items():
        report = runs_by_id[SCENES[name]]
        output = results / Path(report["output"]).name
        verdict = "rejected" if name == "fog" else "accepted"
        if digest(output) != report["output_sha256"] or report["applicability_status"] != verdict:
            raise ValueError(f"Unexpected {name} result")
        with Image.open(path) as source, Image.open(output) as result:
            if verdict == "accepted":
                with Image.open(output.with_stem(output.stem + "_alpha")) as matte:
                    if matte.size != source.size or matte.mode != "L":
                        raise ValueError(f"Invalid {name} matte")
                    Image.fromarray(np.asarray(matte)).save(SLIDER / f"{name}_matte.png")
            elif not np.array_equal(source, result):
                raise ValueError("Rejected sky changed")
            pair(name, source.convert("RGB"), result.convert("RGB"))


def figures(directory):
    for name, target in (("phenomenon_bands", "phenomenon_bands"), ("teaser", "teaser_banner")):
        with Image.open(directory / f"{name}.png") as img:
            Image.fromarray(np.asarray(img.convert("RGB"))).save(ASSETS / f"{target}.png", optimize=True)
    subprocess.run(["pdftoppm", "-singlefile", "-r", "400", "-png",
                    directory / "overview.pdf", ASSETS / "pipeline"], check=True)


WIDTH, HEIGHT, FPS = 960, 540, 25
NAVY, WHITE = "#102837", "#ffffff"


def tag(text, size, light=False):
    # Supersample the type only. The camera views never grow past native size.
    if os.environ.get("SMSP_FONT"):
        font = ImageFont.truetype(os.environ["SMSP_FONT"], size * 3)
    else:
        try:
            font = ImageFont.truetype("Avenir Next.ttc", size * 3)
        except OSError:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", size * 3)
    w, h = round(font.getlength(text) / 3) + 36, size + 21
    label = Image.new("RGBA", (w * 3, h * 3))
    draw = ImageDraw.Draw(label)
    draw.rounded_rectangle((0, 0, w * 3 - 1, h * 3 - 1), radius=30, fill=WHITE if light else NAVY)
    draw.text((w * 1.5, h * 1.5), text, anchor="mm", font=font, fill=NAVY if light else WHITE)
    return label.resize((w, h), Image.Resampling.LANCZOS)


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def frames(panorama, canopy):
    park = [image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS) for image in panorama]
    rim = [image.crop((20, 80, 980, 620)) for image in canopy]
    start = tag("Input", 24), tag("SMSP", 24, True), tag("Same contrast stretch", 21)
    middle = tag("Hard mask", 24), tag("Soft matte", 24, True), None
    finish = None, None, tag("Soft-Matte Sky Purification", 30)
    inset = max(195, middle[0].width + 34, middle[1].width + 34)
    for index in range(FPS * 72 // 10):
        t = index / FPS
        if t < 3:
            left, right = park
            labels = start
            x = 480 + 330 * ease((t - 0.15) / 1.05) - 660 * ease((t - 1.2) / 1.65)
        elif t < 5.6:
            left, right = rim
            labels = middle
            x = WIDTH - inset - (WIDTH - 2 * inset) * ease((t - 3.15) / 2.25)
        else:
            left, right = park
            labels = finish
            x = 150 + 330 * ease((t - 5.6) / 1.30)
        x = round(x)
        frame = right.copy()
        frame.paste(left.crop((0, 0, x, HEIGHT)))
        pen = ImageDraw.Draw(frame)
        pen.line((x, 0, x, HEIGHT), fill=NAVY, width=5)
        pen.line((x, 0, x, HEIGHT), fill=WHITE, width=3)
        pen.ellipse((x - 20, 250, x + 20, 290), fill=WHITE, outline=NAVY)
        for side in (-1, 1):
            pen.line([(x + side * dx, y) for dx, y in ((5, 264), (11, 270), (5, 276))],
                     fill=NAVY, width=3)
        for label, anchor in zip(labels, ("left", "right", "bottom")):
            if label:
                pos = {"left": (24, 22), "right": (WIDTH - label.width - 24, 22),
                       "bottom": ((WIDTH - label.width) // 2, HEIGHT - label.height - 22)}
                frame.paste(label, pos[anchor], label)
        yield frame


def preview(panorama, canopy):
    # One shared palette and ordered dithering keep stationary pixels stable.
    scratch = ROOT / ".work" / "assets"
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        palette = Path(temp) / "palette.png"
        movie = Path(temp) / "preview.rgb"
        with movie.open("wb") as stream:
            for frame in frames(panorama, canopy):
                stream.write(frame.tobytes())
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", movie]
        subprocess.run([*cmd, "-vf", "palettegen", "-frames:v", "1", palette], check=True)
        subprocess.run([*cmd, "-i", palette, "-lavfi", "paletteuse=dither=bayer:bayer_scale=3",
                        "-loop", "0", ASSETS / "smsp_feed_preview.gif"], check=True)


def main():
    required = ("SMSP_BOARDS", "SMSP_INPUTS", "SMSP_RUNS")
    if not all(os.environ.get(key) for key in required):
        raise SystemExit(__doc__)
    boards, inputs, results = (Path(os.environ[key]) for key in required)
    SLIDER.mkdir(parents=True, exist_ok=True)
    panorama, canopy = park_images(boards)
    stress_images(inputs, results)
    figures(Path(os.environ.get("SMSP_FIGURES", ROOT / "paper" / "figures")))
    preview(panorama, canopy)


if __name__ == "__main__":
    main()
