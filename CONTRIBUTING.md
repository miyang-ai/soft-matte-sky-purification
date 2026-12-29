# Contributing to SMSP

## Reproduce the behavior

Use a clean Python environment. Keep the reference image at its original size.

```sh
python -m pip install -e ".[dev]"
python -m pytest -v
smsp-purify --help
smsp-purify benchmark --report output/benchmark.json
```

Include a small deterministic test with each numerical change. Explain the
failure it captures, the old and new measurements on the same inputs, and
whether the paper protocol still applies. For a boundary change, include a
fixed rim or gap mask so a moving region cannot inflate the improvement.
Keep procedural measurements separate from the paper tables.

## Pull requests

Keep each patch focused. Check both input modes, the unchanged-output path,
the CLI reports and the relevant documentation. For page changes, test touch,
keyboard and pointer controls at narrow and wide widths. Follow the
[code of conduct](CODE_OF_CONDUCT.md). Use the [security policy](SECURITY.md)
for private reports.

## Data and privacy

Use procedural fixtures or material that you have the right to redistribute.
Omit private photos, identifying paths, credentials and production logs.
By contributing, you confirm that you have the right to license the contribution
under the applicable project license.

## Publication checks

With FFmpeg (including ffprobe) on the path, run
`python scripts/check_release.py` from the Git checkout. It checks tracked and
new public files, image decoding, link targets, the animated preview and
citation consistency. Supply any extra private search terms through a local
comma-separated `SMSP_DENY` environment variable. Keep those terms out of Git.

For the browser test, install Playwright separately from the reference package.

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/check_page.py
```

The check serves the page on loopback during the test and exercises the
scene switcher, levels, pointer and touch controls, canopy studies and citation
copying. Set `SMSP_BROWSER_PATH` to use an existing Chromium executable.
