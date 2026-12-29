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
