---
name: smsp-sky-purification
description: Reduce low-frequency blotches in large, bright skies of AI-generated images with Soft-Matte Sky Purification (SMSP). Use for sky cleanup, canopy halo and gap inspection, auditing an existing result, or running the procedural controlled-pair benchmark.
license: MIT
compatibility: Requires Python 3.10+, local file access, and permission to run shell commands. Processing runs locally on CPU.
metadata:
  author: MIYANG
  version: "0.1.0"
  repository: "https://github.com/miyang-ai/soft-matte-sky-purification"
---

# Soft-Matte Sky Purification (SMSP)

Use MIYANG's `smsp-purify` CLI to fit the image's own sky gradient, inspect
where the blend applies and deliver a verified RGB PNG with evidence.

## Non-negotiable rules

- Keep the original at native resolution. Never resize, crop or recompress it
  before processing. Use a fresh output directory and preserve earlier work.
- Default to `--mode sky-only` ($B=I$). Use `full` only when the user wants
  whole-frame processing. It can change non-sky pixels even on rejection.
- Always generate and inspect `--matte`, `--board` and `--report`. Run `audit`
  on the saved files. Read both JSON reports.
- Always inspect treetops, enclosed sky, thin clouds and nearby objects at
  native resolution before delivery. A high edge score alone cannot establish
  that the result is acceptable.
- Never bypass a rejected applicability gate with `--no-gate` without explicit
  user confirmation. Explain the residual and risk of losing cloud detail.
  Keep ablations separate from the default result.

## Locate or install the tool

```bash
smsp-purify --help
```

If unavailable, run the following from this repository's root in an active
Python virtual environment.

```bash
python -m pip install -e ".[dev]"
python -m pytest
smsp-purify --help
```

The module entry point is `python -m smsp.cli`. For a requested procedural
benchmark, run `smsp-purify benchmark --report output/benchmark.json`.
Describe the scores as results on the generated fixtures. The paper used
different source scenes.

## Workflow

### Step 1 — Purify the original

```bash
smsp-purify purify --input source.png --mode sky-only \
  --output output/sky.png --matte output/matte.png \
  --soft-matte output/soft.png --support output/support.png \
  --board output/preview.png --report output/run.json
```

Keep `soft.png` for pre-recall weights and `support.png` for the selected
gap pixels. The main matte can reach separated sky pockets with optional
`--seeds` points at verified native `x,y` coordinates. Never guess locations.

### Step 2 — Audit the saved result

```bash
smsp-purify audit --input source.png --output output/sky.png \
  --matte output/matte.png --soft-matte output/soft.png \
  --gaps output/support.png --board output/board.png \
  --report output/audit.json
```

Here `--output` reads the saved result. For a canopy comparison, use the
[fixed rim and gap protocol](../../docs/ACCEPTANCE.md).

### Step 3 — Inspect the evidence

- Read `gate` and `reason` in `run.json`. Compare `residual_mean` and
  `residual_p90` with the limits of 16 and 30. For `skip` or `reject`,
  verify that `changed_pixels` is zero in `sky-only` and the matte is black.
- Open the matte and both boards. Use the shared stretch to find blotches.
  Compare the unstretched original and output at native resolution for
  gray-blue halos, mismatched gaps, tinted objects and missing cirrus.
- Check `mottling_reduction_pct`, `edge_retention`, `outside_matte_change_rate`
  and the gap distances in `audit.json`. A `null` value means the measurement
  was unavailable. Check the [failure cases](../../docs/LIMITATIONS.md)
  before accepting a visually smoother sky.

### Step 4 — Deliver verified files

Return the verified `sky.png`, `matte.png`, `board.png`, `run.json` and
`audit.json` together. Include the pre-recall matte and support when reporting
gap comparisons. State the mode, gate decision and any visible trade-offs.

If the gate skipped or rejected the blend, report that the sky was left
unchanged in the default mode. If the result erased clouds or tinted objects,
keep the source as the recommended image and explain the failed check.
