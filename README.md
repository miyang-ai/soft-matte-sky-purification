# Soft-Matte Sky Purification

[![MIYANG Lab](https://img.shields.io/badge/MIYANG%20Lab-Try%20it-105d6a.svg)](https://lab.miyang.cn/sky/)
[![Project Page](https://img.shields.io/badge/Project-Page-2479a4.svg)](https://miyang-ai.github.io/soft-matte-sky-purification/)
[![License MIT](https://img.shields.io/badge/License-MIT-21815d.svg)](LICENSE)
[![arXiv](https://img.shields.io/badge/arXiv-2612.46857-b31b1b.svg)](https://arxiv.org/abs/2612.46857)
[![Hugging Face Paper](https://img.shields.io/badge/Hugging%20Face-Paper-ffca28.svg)](https://huggingface.co/papers/2612.46857)

<p align="center">
  <a href="https://github.com/MUWINGWANG"><img src="https://avatars.githubusercontent.com/u/253782355?s=96&amp;v=4" width="36" height="36" align="middle" alt="">&nbsp;Muting&nbsp;Wang</a>
  &nbsp;
  <a href="https://github.com/cnJane"><img src="https://avatars.githubusercontent.com/u/124706616?s=96&amp;v=4" width="36" height="36" align="middle" alt="">&nbsp;Jiayin&nbsp;Chen</a>
  &nbsp;
  <a href="https://github.com/zhangssyy"><img src="https://avatars.githubusercontent.com/u/193040644?s=96&amp;v=4" width="36" height="36" align="middle" alt="">&nbsp;Shuangyi&nbsp;Zhang</a>
  &nbsp;
  <a href="https://github.com/itshen"><img src="https://avatars.githubusercontent.com/u/3339564?s=96&amp;v=4" width="36" height="36" align="middle" alt="">&nbsp;Yicheng&nbsp;Xu</a>
</p>

## AI Skill — start here

**[Open `skills/smsp-sky-purification/SKILL.md` →](skills/smsp-sky-purification/SKILL.md)**

The skill walks an agent through installation, native-resolution processing,
an independent audit of the saved PNGs, and a visual check of treetops and thin
clouds. It keeps the original image and respects the applicability gate.

Canonical repository and [direct skill file](https://raw.githubusercontent.com/miyang-ai/soft-matte-sky-purification/main/skills/smsp-sky-purification/SKILL.md)

```text
https://github.com/miyang-ai/soft-matte-sky-purification
```

**Soft-Matte Sky Purification (SMSP)** reduces faint watercolor-like blotches
in large skies in AI-generated images. It estimates a smooth gradient from
the sky already in the image, then blends it back with a weight for each pixel.
It runs locally on a CPU with no training or access to the generator.

[Try the interactive demo on MIYANG Lab →](https://lab.miyang.cn/sky/)

[Read the research note →](https://lab.miyang.cn/soft-matte-sky-purification)

[Explore the project page and its comparison sliders →](https://miyang-ai.github.io/soft-matte-sky-purification/)

[Read the paper on arXiv →](https://arxiv.org/abs/2612.46857)

[View the paper on Hugging Face →](https://huggingface.co/papers/2612.46857)

[Read the manuscript source →](paper/main.tex)

[Visit the MIYANG official website →](https://miyang.cn/)

[![Shared-stretch Park sky wipe, followed by the hard and soft canopy composites](assets/smsp_feed_preview.gif)](https://miyang-ai.github.io/soft-matte-sky-purification/)

The hard part is knowing where to stop. A hard mask leaves some pixels beside
the leaves under a different processing rule from the rest of the sky. Their
color shifts, even as the leaf edges stay sharp. In Park, the hard mask retained
**98.60%** of strong-edge energy while leaving a gray-blue halo.

> [!IMPORTANT]
> Start with `sky-only`. Keep the source and inspect the result at native
> resolution. A passing gate can still erase clouds. A lower mottling score
> alone cannot tell you whether those clouds survived.

## Before / after

Open either side for the full comparison image. A stretch always uses the
same black and white points for both sides. It magnifies subtle differences
for inspection. The CLI saves the result in its original color range.
The JPEGs here are views of the publication material. Measurements use
the original images and saved mattes.

### Park panorama · shared levels stretch

| Input | SMSP with structure-aware base |
| --- | --- |
| [![Mottled sky above the towers](assets/slider/park_src_stretch.jpg)](assets/slider/park_src_stretch.jpg) | [![Smooth gradient over the same park](assets/slider/park_smsp_stretch.jpg)](assets/slider/park_smsp_stretch.jpg) |

Look above the towers. Both sides use black point RGB (137, 150, 98), the
input's 42nd percentile by channel. These aligned panels come from the
comparison board for the 3840 × 2160 Park study.
[Original colors, input](assets/slider/park_src.jpg) ·
[Original colors, SMSP](assets/slider/park_smsp.jpg)

### Park canopy · original colors, before gap recall

| Hard mask | Soft matte |
| --- | --- |
| [![A gray-blue block beside the outer leaves](assets/slider/canopy_hard.jpg)](assets/slider/canopy_hard.jpg) | [![Soft transitions between leaves and open sky](assets/slider/canopy_soft.jpg)](assets/slider/canopy_soft.jpg) |

Mean rim lightness was 82.92 in the [input](assets/slider/canopy_input.jpg),
79.47 with the hard mask and 82.65 with the soft matte. The two composites
differed by ΔE 4.02 at the rim and 0.13 in open sky. The
[red overlay](assets/slider/canopy_diff.jpg) marks excluded pixels with
soft weight above 0.3. Table 1 measures the subset above 0.9.

### Park canopy gaps · shared levels stretch

| Input · ΔE 2.04 | Soft only · 4.84 | Leaf density · 2.83 | Guarded SMSP · 1.98 |
| --- | --- | --- | --- |
| [![Input gaps](assets/slider/gaps_input.jpg)](assets/slider/gaps_input.jpg) | [![Missed sky patches](assets/slider/gaps_soft.jpg)](assets/slider/gaps_soft.jpg) | [![Small gaps recovered](assets/slider/gaps_density.jpg)](assets/slider/gaps_density.jpg) | [![Guarded sky recall](assets/slider/gaps_smsp.jpg)](assets/slider/gaps_smsp.jpg) |

Follow the patch crossed by a few branches at upper right. The leaf-density
test misses it. Connected-sky support recovers it while the chroma guard
limits spill onto nearby light objects. Table 2 compares the same 51,785 gap
pixels in a **single scene** with five pocket seeds.

### City sky · sky-only

| Input, shared stretch | SMSP, shared stretch |
| --- | --- |
| [![City sky input](assets/slider/city_src_stretch.jpg)](assets/slider/city_src_stretch.jpg) | [![City sky output](assets/slider/city_smsp_stretch.jpg)](assets/slider/city_smsp_stretch.jpg) |

Mottling fell by 93.6% with edge retention of 0.9998.
[Input](assets/slider/city_src.jpg) · [Output](assets/slider/city_smsp.jpg) ·
[Matte](assets/slider/city_matte.png)

### Lake · sky-only

| Input, shared stretch | SMSP, shared stretch |
| --- | --- |
| [![Sky above the lake](assets/slider/lake_src_stretch.jpg)](assets/slider/lake_src_stretch.jpg) | [![Purified lake sky](assets/slider/lake_smsp_stretch.jpg)](assets/slider/lake_smsp_stretch.jpg) |

Mottling fell by 95.0% with edge retention of 0.9986. Inspect the ridge.
[Input](assets/slider/lake_src.jpg) · [Output](assets/slider/lake_smsp.jpg) ·
[Matte](assets/slider/lake_matte.png)

### Cloud sky · failure case

| Input | Accepted, clouds flattened |
| --- | --- |
| [![Cloud texture in the input](assets/slider/cloud_src.jpg)](assets/slider/cloud_src.jpg) | [![Clouds lost despite gate acceptance](assets/slider/cloud_smsp.jpg)](assets/slider/cloud_smsp.jpg) |

The fit passed with mean residual 13.7 and p90 28.3. Mottling fell by 96.6%,
but the altocumulus flattened. Edge retention fell to 0.9397.
[Inspect the matte](assets/slider/cloud_matte.png) and
[read about thin cirrus and overcast skies](docs/LIMITATIONS.md).

### Fog · gate rejection

| Input | Returned unchanged |
| --- | --- |
| [![Mist and meadow](assets/slider/fog_src.jpg)](assets/slider/fog_src.jpg) | [![Identical fog result](assets/slider/fog_smsp.jpg)](assets/slider/fog_smsp.jpg) |

A quadratic field cannot describe the mist within the residual limits. The
gate sets the matte to zero. Under `sky-only` every decoded RGB byte is preserved.

## Installation

Use Python 3.10 or newer in a virtual environment. The package depends on
NumPy, SciPy, Pillow and scikit-image. The development extra adds pytest.

```bash
git clone https://github.com/miyang-ai/soft-matte-sky-purification.git
cd soft-matte-sky-purification
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -v
smsp-purify --help
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`.
The module entry point is `python -m smsp.cli`.

## Quick start

Run the following on a native-size RGB image. To try the workflow with a
bundled preview, replace `source.png` in both commands with
`assets/slider/city_src.jpg`. JPEG decoding changes the input pixels, so the
resulting scores will differ from Table 3.

```bash
smsp-purify purify --input source.png --mode sky-only \
  --output output/sky.png --matte output/matte.png \
  --soft-matte output/soft.png --support output/support.png \
  --board output/preview.png --report output/run.json

smsp-purify audit --input source.png --output output/sky.png \
  --matte output/matte.png --soft-matte output/soft.png \
  --gaps output/support.png --board output/board.png \
  --report output/audit.json

smsp-purify benchmark --report output/benchmark.json
```

- **Purify** writes an RGB PNG, the final grayscale matte, optional pre-recall
  weights and candidate support. Check `gate`, `reason` and the two RGB
  residuals in `run.json`. A `skip` means insufficient sky evidence. A `reject`
  means the residual exceeded a limit. Both return the selected base.
- **Audit** reads the saved `--output` and `--matte`. Compare both rows of
  images in `board.png`, then check the matte heatmap and changed pixels.
  Inspect the full-size treetops and thin clouds. The
  [acceptance protocol](docs/ACCEPTANCE.md) explains fixed rim and gap masks.
- **Benchmark** runs three procedural scenes across scales 8, 16, 32 and
  48 px and strengths 0.06, 0.12 and 0.20. It reports each pair and means
  across the 36 pairs. These are newly measured scores on procedural scenes.
  Table 4 below uses the paper's source images.

All commands print JSON on success. `--report` saves the same JSON. Exit code
`0` includes successful skips and rejections, `1` denotes file or decoding
failure, and `2` indicates invalid options or input shape. A JSON `null` marks
an unavailable measurement.

### Modes and ablations

| Option | Effect |
| --- | --- |
| `--mode sky-only` | Default. Use the input as the base, $B=I$. |
| `--mode full` | Process the whole frame first, including on a skip or rejection. |
| `--seeds X,Y [X,Y ...]` | Offer native pixel locations to reach isolated sky pockets. Only points within ΔE ≤ 6 of the field are admitted. |
| `--hard-mask` | Threshold the main matte at 0.5. The Park study used a tuned mask. |
| `--no-gap-recall` | Stop at the main matte. Combine with `--hard-mask` for a binary ablation before recall. |
| `--no-chroma-guard` | Remove the connected-sky color guard. Light objects can turn blue. |
| `--no-gate` | Bypass residual rejection for a deliberate ablation. Minimum evidence requirements still apply. |

## Python API

```python
from smsp import audit_sky_files, purify_sky_file

run = purify_sky_file(
    "source.png", "output/sky.png", mode="sky-only",
    matte="output/matte.png", report="output/run.json",
)
audit = audit_sky_files(
    "source.png", "output/sky.png", "output/matte.png",
    board="output/board.png",
)
print(run.report["gate"], audit["mottling_reduction_pct"], audit["edge_retention"])
```

For arrays, use an aligned `H × W × 3` NumPy `uint8` RGB image. The matte
contains floating-point blend weights in $[0,1]$. It describes the amount of
sky correction at each pixel.

```python
import numpy as np
from PIL import Image
from smsp import audit_sky_arrays, purify_sky_image

with Image.open("source.png") as image:
    rgb = np.asarray(image.convert("RGB"))
run = purify_sky_image(rgb)
measurements = audit_sky_arrays(
    rgb, run.image, run.matte,
    gaps=run.recall_support, soft_matte=run.soft_matte,
)
assert np.array_equal(run.image[run.matte == 0], rgb[run.matte == 0])
print(measurements["gaps"])
```

The array audit uses the exact weights provided. Use the file audit to measure
outside-matte changes with the saved 8-bit matte as in Table 3.

## Method and evidence

> Muting Wang, Jiayin Chen, Shuangyi Zhang, and Yicheng Xu. **Soft-Matte Sky Purification for
> Low-Frequency Mottling in AI-Generated Images**. 2026.

[Paper source and build instructions](paper/README.md) ·
[References](paper/references.bib) · [Citation metadata](CITATION.cff)

[![Park sky and canopy comparisons from the paper](assets/teaser_banner.png)](paper/figures/teaser.png)

### Pipeline

[![From sky core to field fit, gate, continuous matte, guarded gap recall and composite](assets/pipeline.png)](paper/figures/overview.pdf)

1. **Fit the sky.** Erode the bright blue sky region by 24 px and fit a
   quadratic RGB field $F$ with three rounds of robust reweighting.
2. **Test applicability.** Skip an insufficient core. Reject a fit whose
   mean RGB residual exceeds 16 or whose 90th percentile exceeds 30.
3. **Blend gradually.** Use $\ell=1-\mathrm{smoothstep}(4,24,\Delta E(I,F))$
   on supported pixels. Guide the matte $a$ with Lab lightness.
4. **Recover enclosed sky.** Combine foliage density and chroma-guarded
   connected sky into $g$. Set $\hat a=\max(a,g)$ and blend
   $I'=B(1-\hat a)+F\hat a$. An incremental update preserves the existing
   composite's bytes wherever the recall weight adds nothing.

[![Coarse and fine Gaussian differences in the same Park window](assets/phenomenon_bands.png)](paper/figures/phenomenon_bands.png)

Mottling $M$ is the standard deviation of $G_8L-G_{48}L$ in the eroded sky
region. The finer $G_1L-G_3L$ band highlights leaf and facade structure.
Cloud texture also contributes to the coarser band.

### Stress images · Table 3

| Image | Gate | Drop in M ↑ | Edge retention ↑ | Outside matte ↓ | Outcome |
| --- | --- | ---: | ---: | ---: | --- |
| City sky | accept | 93.6% | 0.9998 | 0.10% | Purified |
| Lake | accept | 95.0% | 0.9986 | 0.01% | Purified |
| Snow field | accept | 81.5% | 0.9816 | 0.01% | Cirrus flattened |
| Blue wall | accept | 41.0% | 0.9987 | 0.03% | Wall excluded |
| Glass curtain | accept | n/a | 1.0000 | 0.01% | Facade kept, overcast flattened |
| Cloud sky | accept | 96.6% | 0.9397 | 0.00% | Clouds flattened |
| Fog | reject | n/a | 1.0000 | 0 | Unchanged |
| Ocean reflection | reject | n/a | 1.0000 | 0 | Unchanged |
| Courtyard wall | skip | n/a | 1.0000 | 0 | Unchanged |
| Canopy gaps | skip | n/a | 1.0000 | 0 | Unchanged |

An inactive branch or empty measurement region yields n/a. Outside-matte
rates count any changed RGB byte at $\hat a<0.01$ and are rounded.
The six accepted stress images all had empty gap-recall support.

### Controlled pairs · Table 4

| Method | Flat error reduction ↑ | Complement MAE ↓ | Edge retention ↑ | Changed outside K ↓ |
| --- | ---: | ---: | ---: | ---: |
| Gaussian blur | 0.284 | 0.0489 | 0.0441 | 0.850 |
| Guided filter | 0.463 | 0.0186 | 0.7786 | 0.903 |
| Debanding | 0.296 | 0.0040 | 0.9908 | 0.431 |
| SMSP (structure-aware base) | **0.692** | 0.0179 | 0.9880 | 0.877 |
| SMSP ($B=I$) | **0.692** | **0.0031** | **0.9986** | **0.182** |

The target replaces core $K$ with its fitted field before noise injection.
Outside $K$ includes sky beyond the erosion rim. A change here exceeds one
8-bit level in any channel. The controlled pairs test recovery inside a
quadratic sky core. The Park comparisons separately examine foliage gaps.

For implementation details see [the algorithm](docs/ALGORITHM.md),
[acceptance checks](docs/ACCEPTANCE.md) and [limitations](docs/LIMITATIONS.md).
The [procedural benchmark](src/smsp/benchmark.py) and test suite generate
their own inputs. Rebuilding the curated media with
[`scripts/build_assets.py`](scripts/build_assets.py) requires the original
boards (`SMSP_BOARDS`), stress PNGs (`SMSP_INPUTS`), sky-only reports and
results (`SMSP_RUNS`), Poppler and FFmpeg. These source archives are separate
from the public comparison images.

## BibTeX

```bibtex
@unpublished{xu2026smsp,
  title  = {Soft-Matte Sky Purification for Low-Frequency Mottling in AI-Generated Images},
  author = {Wang, Muting and Chen, Jiayin and Zhang, Shuangyi and Xu, Yicheng},
  year   = {2026},
  note   = {arXiv:2612.46857},
  url    = {https://arxiv.org/abs/2612.46857}
}
```

## Contributors

[Author affiliations, research contributions and software credits](CONTRIBUTORS.md) ·
[How to contribute](CONTRIBUTING.md)

## Brand and license

The [MIT License](LICENSE) covers the source code. The manuscript, figures and
preview images have separate rights described in [paper/README.md](paper/README.md).
MIYANG and associated branding remain the property of their owners.
See [TRADEMARKS.md](TRADEMARKS.md).

Copyright © 2026 MIYANG Technology (Shanghai) Co., Ltd.
