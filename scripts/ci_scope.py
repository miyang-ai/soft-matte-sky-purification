"""Select the smallest CI suite covering the complete push or PR diff."""

from collections.abc import Iterable
from pathlib import PurePosixPath
import os
import subprocess
import sys


def classify(paths: Iterable[str]) -> str:
    scope = "docs"
    for name in paths:
        path = PurePosixPath(name)
        root = path.parts[0]
        if name == "CITATION.cff":
            continue
        if path.suffix == ".md" and (len(path.parts) == 1 or root in {"docs", "paper", "skills"}):
            continue
        if root == "paper" and path.suffix in {".tex", ".bib", ".bst", ".sty", ".pdf", ".png"}:
            continue
        if name == "index.html" or (
            root == "assets" and path.suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp"}
        ):
            scope = "page"
            continue
        # Code, packaging, workflow changes and unrecognized inputs all run the matrix.
        return "full"
    return scope


def scope_for_diff(base: str, head: str = "HEAD") -> str:
    if not base or not base.strip("0"):
        return "full"
    # Count both sides of renames. NUL delimiters keep unusual file names intact.
    diff = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"],
        capture_output=True,
    )
    if diff.returncode:
        print("Base unavailable. Running all checks.", file=sys.stderr)
        return "full"
    return classify(os.fsdecode(name) for name in diff.stdout.split(b"\0") if name)


if __name__ == "__main__":
    print(f"scope={scope_for_diff(sys.argv[1])}")
