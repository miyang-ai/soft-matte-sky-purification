"""Audit the public working tree, including new files that Git would add.

Run python scripts/check_release.py with Pillow and ffprobe installed.
Supply additional private strings locally via SMSP_DENY (comma-separated).
ASCII names of up to five letters match at non-letter boundaries. Other
terms match as literal substrings. Both checks ignore ASCII case.
Checks use files on disk, without fetching any URLs or writing a report.
"""

from __future__ import annotations

from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
SLIDER = "assets/slider/"
PREVIEW = "assets/smsp_feed_preview.gif"
BST_SHA256 = "e38e6166bd7b1e6d23a1b79dcdb55c656e4fcdbe91bdf6b50d827e6b5d1aacfc"
PAPER_URL = "https://arxiv.org/abs/2612.46857"
PAPER_ID = PAPER_URL.rsplit("/", 1)[-1]
# Match even an empty or malformed reference after a known prefix.
PAPER_REFERENCE = re.compile(
    rb"(?:arxiv\.org/(?:abs|pdf|html)/|huggingface\.co/papers/|badge/arxiv[-_]|"
    rb"arxiv\s*:\s*|eprint\s*=\s*[{\x22']\s*|(?=\d{4}\.\d{4}))"
    rb"(\d{4}\.\d{4,5}\b)?"
)
PLACEHOLDER = re.compile(rb"arxiv[_-](?:id|xxxx)|\bid\s+pending\b")
LOCAL = re.compile(rb"[\\/](?:users|home|volumes|tmp|private|opt/homebrew)[\\/]|file:/{3}")


def release_files() -> set[str]:
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    )
    return {os.fsdecode(name) for name in names.split(b"\0") if name}


def private_match(content: bytes, term: bytes) -> bool:
    """Match a private term in lowercased bytes, including identifier parts.

    >>> private_match(b"mistake", b"mist")
    False
    >>> private_match(b"defrost", b"frost")
    False
    >>> private_match(b"demo_mist_map", b"mist")
    True
    >>> private_match(b"myprivatekey", b"private")
    True
    >>> private_match(b"prefix1.2suffix", b"1.2")
    True
    >>> private_match(b"prefix1x2suffix", b"1.2")
    False
    """
    if term not in content:
        return False
    if len(term) <= 5 and term.isalpha():
        return re.search(rb"(?<![a-z])" + term + rb"(?![a-z])", content) is not None
    return True


def scan(label, content, denied, errors):
    lowered = content.lower()
    if LOCAL.search(lowered):
        errors.append(f"{label}: local filesystem path")
    if PLACEHOLDER.search(lowered) or any(
        match[1] != PAPER_ID.encode() for match in PAPER_REFERENCE.finditer(lowered)
    ):
        errors.append(f"{label}: expected arXiv identifier {PAPER_ID}")
    for index, word in enumerate(denied, 1):
        if private_match(lowered, word):
            errors.append(f"{label}: private string #{index}")


def inspect_files(files, denied, errors):
    dimensions = {}
    for name in sorted(files):
        path = ROOT / name
        scan(f"{name} (name)", name.encode(), denied, errors)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ROOT):
            errors.append(f"{name}: missing file or unsafe link")
            continue
        content = path.read_bytes()
        if not content and name != ".nojekyll":
            errors.append(f"{name}: empty file")
        scan(name, content, denied, errors)
        if name == "paper/main.tex" and (
            not re.search(rb"\bluminance\b", content)
            or re.search(rb"lu[ \t]*%[ \t]*\r?$", content, re.M)
        ):
            errors.append(f"{name}: expected intact luminance with no TeX line splits")
        # The original BibTeX style includes a trailing space on line 2.
        if name == "paper/ieeenat_fullname.bst":
            if hashlib.sha256(content).hexdigest() != BST_SHA256:
                errors.append(f"{name}: expected the unmodified v3 bibliography style")
        elif b"\0" not in content and any(row.endswith((b" ", b"\t")) for row in content.splitlines()):
            errors.append(f"{name}: trailing whitespace")
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
            continue
        try:
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                for frame in ImageSequence.Iterator(image):
                    frame.load()
                    metadata = repr((frame.info, dict(frame.getexif()))).encode()
                    scan(f"{name} (metadata)", metadata, denied, errors)
                dimensions[name] = image.size
                if name.endswith("_matte.png") and image.mode != "L":
                    errors.append(f"{name}: expected an 8-bit grayscale matte")
        except (OSError, SyntaxError, ValueError) as exc:
            errors.append(f"{name}: image decoding failed ({exc})")
    return dimensions


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id" or (tag == "a" and key == "name"):
                self.ids.append(value)
            elif key in {"href", "src", "poster", "data-src"}:
                self.links.append(value or "")
            elif key == "srcset" and value:
                self.links.extend(item.split()[0] for item in value.split(",") if item.strip())


def references(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    page = Links()
    if name == "script.js":
        page.links = re.findall(
            r"""["'\x60]((?:\./)?assets/[^"'\x60]+|#[a-z][\w-]*)["'\x60]""", text
        )
        return page
    if name.endswith(".md"):
        text = re.sub(r"(?ms)^\x60{3}.*?^\x60{3}.*?$", "", text)
        page.links.extend(re.findall(r"\]\(\s*<?([^\s)>]+)>?", text))
        page.links.extend(re.findall(r"(?m)^\s*\[[^\]]+\]:\s*<?([^\s>]+)", text))
        for title in re.findall(r"(?m)^#+\s+(.+)$", text):
            page.ids.append(re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-"))
    page.feed(text)
    page.close()
    return page


def check_links(files, errors):
    pages = {}
    counts = Counter()
    paper_pages = ("index.html", "README.md", "paper/README.md")
    entries = (*paper_pages, "script.js")
    markdown = sorted(f for f in files if f.endswith(".md") and f not in entries)
    for name in (*entries, *markdown):
        if name not in files:
            errors.append(f"{name}: required entry point missing")
            continue
        if name not in pages:
            pages[name] = references(name)
        page = pages[name]
        if name in paper_pages and PAPER_URL not in page.links:
            errors.append(f"{name}: missing paper link to {PAPER_URL}")
        for anchor, count in Counter(page.ids).items():
            if count > 1:
                errors.append(f"{name}: duplicate anchor #{anchor}")
        for link in page.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            counts[name] += 1
            target = "index.html" if name == "script.js" else name
            if url.path:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
            if target not in files and (ROOT / target).is_dir():
                # GitHub also renders nonempty directories such as the paper figures.
                if not url.fragment and any(f.startswith(target + "/") for f in files):
                    continue
                target = posixpath.join(target, "README.md")
            if not link or target not in files or not (ROOT / target).is_file():
                errors.append(f"{name}: unresolved local link {link!r}")
            elif url.fragment and target.endswith((".html", ".md")):
                if target not in pages:
                    pages[target] = references(target)
                if unquote(url.fragment) not in pages[target].ids:
                    errors.append(f"{name}: unresolved anchor {link!r}")
        if name in entries and not counts[name]:
            errors.append(f"{name}: no local links found")
    return counts


def check_citation(files, errors):
    if "CITATION.cff" not in files:
        errors.append("CITATION.cff: missing citation metadata")
    else:
        metadata = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        preferred = metadata.partition("preferred-citation:")[2]
        if PAPER_URL not in preferred:
            errors.append(f"CITATION.cff: preferred citation must link to {PAPER_URL}")
    if not {"index.html", "README.md"} <= files:
        return
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    citation = re.search(r'<code id="bib-code">(.+?)</code>', html, re.S)
    block = re.search(r'```bibtex\n(.+?)\n```', readme, re.S)
    if not citation or not block or citation[1].strip() != block[1].strip():
        errors.append("README and page must contain identical BibTeX")
    elif PAPER_URL not in block[1]:
        errors.append(f"BibTeX must link to {PAPER_URL}")


def check_sliders(dimensions, errors):
    variants = ("src", "smsp", "src_stretch", "smsp_stretch")
    groups = {s: variants for s in ("park", "city", "lake", "cloud", "bluewall", "fog")}
    groups["canopy"] = ("input", "hard", "soft", "diff")
    groups["gaps"] = ("input", "soft", "density", "smsp")
    for group, suffixes in groups.items():
        images = [f"{SLIDER}{group}_{s}.jpg" for s in suffixes]
        if group in {"city", "lake", "cloud", "bluewall"}:
            images.append(f"{SLIDER}{group}_matte.png")
        for name in images:
            if name not in dimensions:
                errors.append(f"{name}: required comparison image missing")
        if len({dimensions.get(name) for name in images}) > 1:
            errors.append(f"{group}: comparison dimensions differ")
    for suffix in ("", "_stretch"):
        pair = [f"{SLIDER}fog_{side}{suffix}.jpg" for side in ("src", "smsp")]
        if all(name in dimensions for name in pair):
            if (ROOT / pair[0]).read_bytes() != (ROOT / pair[1]).read_bytes():
                errors.append(f"{pair[1]}: rejected scene changed")


def check_preview(dimensions, errors):
    if PREVIEW not in dimensions:
        errors.append(f"{PREVIEW}: missing or undecodable")
        return
    try:
        info = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=codec_name,width,height,nb_frames:format=duration,size", "-of", "json",
            PREVIEW,
        ], cwd=ROOT))
        video = info["streams"][0]
        width, height = video["width"], video["height"]
        duration = float(info["format"]["duration"])
        size = int(info["format"]["size"])
        frames = int(video["nb_frames"])
        print(f"Preview: {width}x{height}, {frames} frames, {duration:.3f} s, {size} bytes")
        if (video["codec_name"] != "gif" or (width, height) != (960, 540) or frames < 2
                or abs(duration - 7.2) > 0.05 or size > 4_000_000):
            errors.append(f"{PREVIEW}: expected an animated 960x540 GIF, 7.2 s, at most 4 MB")
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, IndexError) as exc:
        errors.append(f"{PREVIEW}: ffprobe failed ({exc})")


def main() -> int:
    files = release_files()
    denied = [t.strip().lower().encode() for t in os.getenv("SMSP_DENY", "").split(",") if t.strip()]
    errors = []
    dimensions = inspect_files(files, denied, errors)
    counts = check_links(files, errors)
    check_citation(files, errors)
    for figure in ("pipeline", "phenomenon_bands", "teaser_banner"):
        if f"assets/{figure}.png" not in dimensions:
            errors.append(f"assets/{figure}.png: missing or undecodable")
    check_sliders(dimensions, errors)
    check_preview(dimensions, errors)
    print(f"Release: {len(files)} files, {len(dimensions)} images, {len(denied)} private rules")
    print("Local links: " + ", ".join(f"{name} {count}" for name, count in counts.items()))
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    print("Release checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
