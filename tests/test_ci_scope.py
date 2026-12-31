"""Keep docs fast without skipping checks on mixed or unknown changes."""

import pytest

from scripts.ci_scope import classify, scope_for_diff


@pytest.mark.parametrize(("paths", "expected"), [
    ([], "docs"),  # Empty attribution commit with a known base.
    (["README.md", "CONTRIBUTORS.md", "CITATION.cff", "paper/main.tex"], "docs"),
    (["docs/ALGORITHM.md", "paper/README.md", "paper/references.bib"], "docs"),
    (["skills/smsp-sky-purification/SKILL.md"], "docs"),
    (["index.html", "CITATION.cff"], "page"),
    (["assets/slider/lake_src.jpg", "README.md"], "page"),
    (["README.md", "src/smsp/core.py"], "full"),
    (["index.html", "script.js"], "full"),
    (["styles.css"], "full"),
    ([".github/workflows/ci.yml"], "full"),
    (["pyproject.toml"], "full"),
    (["tests/test_release.py"], "full"),
    (["scripts/check_page.py"], "full"),
    (["docs/example.py"], "full"),
    (["paper/generate.py"], "full"),
    (["unknown-file"], "full"),
])
def test_scope(paths, expected):
    assert classify(paths) == expected


@pytest.mark.parametrize("base", ["", "0" * 40, "f" * 40])
def test_no_usable_base_runs_everything(base):
    assert scope_for_diff(base) == "full"
