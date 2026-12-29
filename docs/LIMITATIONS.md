# Where SMSP can fail

Use SMSP on large, clear or lightly clouded skies of moderate to high brightness.
Its quadratic field can preserve a broad gradient. It cannot distinguish all
intentional variations from low-frequency mottling. Start with `sky-only` and
keep the original available for review.

## Cloud texture can disappear after an accepted fit

The gate measures the distance from observed sky to a quadratic surface.
A smooth fit can erase weather that matters to the scene.

| Stress image | What the gate and scores show | What to inspect |
| --- | --- | --- |
| Cloud sky | Accepted with mean 13.7 and p90 28.3. Mottling fell 96.6% and edge retention was 0.9397. | Textured altocumulus was flattened. Compare the shape and shading of individual clouds. |
| Snow field | Accepted with an 81.5% drop in mottling and 0.9816 edge retention. | Thin cirrus disappeared. Check the faint streaks above the snow. |
| Glass curtain | Accepted with 1.0000 edge retention. The eroded sky measurement region was empty. | The facade survived while the overcast layer above it flattened. |

If the weather carries the scene, keep the original when its texture changes.
See the [stress comparisons](../paper/figures/stress_cases.png) and
[Table 3](../paper/main.tex).

## The automatic core depends on brightness and geometry

Dark-blue zeniths with luma ≤ 110 can be missed. Thin sky slivers can vanish
under the 24 px erosion. With fewer than 4,096 core pixels or 32 grid samples
the fit is skipped. Optional seeds help reach pockets only after a field has
been fitted. They cannot rescue a missing core.

Fog and Ocean reflection failed the residual gate. Courtyard wall and Canopy
gaps lacked a sufficient core. All four returned unchanged under `sky-only`.
In `full` mode a skip or rejection still returns a processed whole-frame base.
Use the original if the user requires exact preservation of non-sky pixels
and the result shows spill.

## Foliage and sky-colored objects can confuse recall

Green dominance is a rough foliage cue. The chroma guard restricts connected
growth and can protect neutral objects near trees. In Park, removing it
recolored a white sculpture. A blue sign touching the canopy can match the sky
in both lightness and chroma. Review signs, glass, pale objects and gaps between
buildings at native resolution. Compare with `--no-gap-recall` if an object
appears tinted.

## What the experiments establish

- The [halo](../paper/figures/canopy_halo.png) and
  [gap](../paper/figures/canopy_gaps.png) measurements come from one
  $3840\times2160$ Park scene ($n=1$) with a tuned mask and five pocket
  seeds. Their effect sizes apply to that scene.
- The six accepted stress images had empty recall support. They provide
  evidence about sky fitting and texture loss, with no direct test of recall.
- The 36 controlled pairs use quadratic targets from three scenes. They test
  recovery under that assumption. The local [benchmark](../src/smsp/benchmark.py)
  uses procedural scenes and the same scales and strengths. Its measured scores
  belong to those scenes. Table 4 reports results for the paper's source images.

For a new image, follow the [acceptance checks](ACCEPTANCE.md) before delivery.
