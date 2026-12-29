# Boundary-aware acceptance

**Inspect the sky, the canopy rim and the gaps separately.** In Park, a hard
mask retained 98.60% of strong-edge energy while mean rim lightness fell from
82.92 to 79.47. The branches still had strong edges. Adjacent sky pixels
received different treatments, leaving a gray-blue halo. The soft matte kept
rim lightness at 82.65 with 98.41% edge retention. The global score alone
would favor the visibly worse boundary.

## Save an aligned pair

Use the native source and a fresh output directory. Keep the RGB PNG, final
matte, pre-recall matte, candidate support and both JSON reports together.

```bash
smsp-purify purify --input source.png --mode sky-only \
  --output output/sky.png --matte output/matte.png \
  --soft-matte output/soft.png --support output/support.png \
  --board output/preview.png --report output/run.json

smsp-purify audit --input source.png --output output/sky.png \
  --matte output/matte.png --soft-matte output/soft.png \
  --gaps output/support.png --board output/board.png \
  --report output/audit.json
```

During `audit`, `--output` points to the existing result. The audit independently
checks the normal gate on the source. Read `run.json` to see the actual mode,
flags and gate decision used to produce the image.

## Inspect the board and full-size pixels

1. **Gate.** Check `core_pixels`, `residual_mean`, `residual_p90` and `gate`.
   A mean above 16 or p90 above 30 rejects the blend. A `skip` means insufficient
   evidence. In either case, `sky-only` should have zero changed pixels and a
   black matte. A `bypass` identifies an ablation. A gate pass still requires
   visual inspection.
2. **Stretched sky.** The middle row uses the input's 42nd percentile per
   channel as the black point on both sides. Look for remaining blotches and
   abrupt changes in the gradient. Return to the top row to judge actual color
   and check whether thin cloud streaks survived.
3. **Unstretched rim.** Open the original and output at native resolution.
   Trace outer leaves, branches and building edges. Look for gray-blue blocks
   or a sharp change in sky brightness next to a leaf.
4. **Enclosed sky.** Compare gaps with nearby open sky. Check both small holes
   and larger patches crossed by branches. Review neutral objects for tint.
   The bottom row shows the matte from navy to yellow and a change map in
   white. Optional rim and gap masks appear in cyan and pink on that map.

## Interpret the measurements

| Field | Measurement | Decision aid |
| --- | --- | --- |
| `mottling_before`, `mottling_after` | Standard deviation of $G_8L-G_{48}L$ on the same region, obtained by eroding $\hat a\ge0.9$ by 96 px. | Lower values can also mean lost cloud texture. An empty region yields `null`. |
| `mottling_reduction_pct` | Percentage decrease from the input value. | Undefined for a zero or missing baseline. |
| `edge_retention` | Output sum of Lab lightness gradient magnitudes divided by the input sum at the same strong input pixels. Gaussian $\sigma=1.2$, strongest 10% by default, 15% for Park. | A value near unity can coexist with a halo. |
| `outside_matte_change_rate` | Fraction of pixels with $\hat a<0.01$ where any RGB byte changed. | Inspect `outside_matte_changed` as well. A rate displayed as 0.00% can be rounded. |
| `changed_at_zero` | Count of RGB changes at zero weight in the supplied matte. | In `sky-only` an exact zero in memory preserves input bytes. A saved 8-bit matte rounds small weights. |

Table 3 uses the saved matte. Its outside-matte rate differs from Table 4's
`changed_outside_core`, which counts changes greater than one 8-bit level
outside the eroded fitting core $K$. The soft matte can extend beyond $K$.

## Compare boundary variants on fixed pixels

For a focused study, prepare aligned binary grayscale PNGs with white marking
the selected pixels. Keep them unchanged across runs.

- **`masks/rim.png`** selects the sky rim. For the Table 1 definition, select
  sky excluded by the reference hard mask with soft weight $a>0.9$. The
  [red overlay](../paper/figures/canopy_halo.png) uses the broader $a>0.3$
  criterion. The 448,797 excluded pixels in the upper 78% refer to that
  broader set.
- **`masks/gaps.png`** is `output/support.png` intersected with a fixed canopy
  region. Use the guarded run's `output/soft.png` to select nearby open sky
  with $a\ge0.98$ within 60 px, excluding the gap set. A run without recall
  still needs the same gap and open-sky sets for comparison.

```bash
smsp-purify purify --input source.png --no-gap-recall \
  --output output/before-recall.png --matte output/before-recall-matte.png \
  --board output/before-recall-board.png --report output/before-recall.json

smsp-purify audit --input source.png --output output/before-recall.png \
  --matte output/before-recall-matte.png --soft-matte output/soft.png \
  --rim masks/rim.png --gaps masks/gaps.png --edge-percent 15 \
  --board output/local-before.png --report output/local-before.json

smsp-purify audit --input source.png --output output/sky.png \
  --matte output/matte.png --soft-matte output/soft.png \
  --rim masks/rim.png --gaps masks/gaps.png --edge-percent 15 \
  --board output/local-after.png --report output/local-after.json
```

Read `rim.mean_L_before` and `rim.mean_L_after` for darkening. The rim's
`mean_delta_e` averages per-pixel CIE76 distances between the supplied pair.
Table 1 compares the hard and soft composites directly. An input-to-output
audit measures a different pair.

The `gaps` fields `delta_e_before` and `delta_e_after` measure the distance
between **mean Lab colors** of the fixed gap and open-sky sets. In
[Park](../paper/figures/canopy_gaps.png), this distance went from 2.04 in
the input to 4.84 before recall and 1.98 after guarded recall. If a set is
empty, record the comparison as unavailable. These single-scene values provide
context for review. Avoid using them as universal thresholds.

Withhold a candidate if the sky has lost intended weather, the rim has
darkened, gaps stand out or a non-sky object has changed color. Preserve the
source and describe the issue. See [limitations](LIMITATIONS.md) and the
[audit implementation](../src/smsp/audit.py).
