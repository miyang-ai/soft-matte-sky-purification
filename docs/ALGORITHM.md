# Soft-Matte Sky Purification

SMSP estimates the broad color gradient of the sky from the image itself. A matte
controls how much of that gradient to use at each pixel. A leaf can keep its
original color while the small patch of sky between leaves receives the same
treatment as the open sky.

See [the pipeline diagram](../paper/figures/overview.pdf) and
[Section 3 and Appendices A and C](../paper/main.tex). The implementation splits
the [image operators](../src/smsp/ops.py) from the [pipeline](../src/smsp/core.py).

## Data flow

```text
Input I → choose base B and detect sky core K
          ├── insufficient evidence → skip → return B and a zero matte
          └── sufficient evidence
                ↓
          Fit field F and check the RGB residual on K
          ├── above either limit → reject → return B and a zero matte
          └── pass → compute main matte a → blend B and F using a
                                                    ↓
                                    Recall gaps and add field weight
                                                    ↓
                                         Output I′ and final matte
```

For the main matte $a$ and recall matte $g$, the ideal composite is

$$
\hat a=\max(a,g), \qquad I'=B(1-\hat a)+F\hat a.
$$

The default `sky-only` mode uses $B=I$. The `full` mode first processes the
entire frame. Both modes estimate the sky from the original image $I$. Spatial
distances use native pixels. The RGB gate uses 8-bit units, while the
matte uses CIE76 distance in Lab.

## Core, fit and gate

Keep bright blue components touching the top row. If none touch it, keep the
largest candidate component. Fill holes and erode to form $K$. This inset keeps
many mixed pixels at the skyline out of the fit.

On the sampling grid in $K$, fit each RGB channel by least squares to the basis
$[1,x,y,xy,x^2,y^2]$ in normalized image coordinates. At each round of iteratively
reweighted least squares (IRLS), compute the RGB residual norm $r=\lVert I-F\rVert_2$.
Use the median $m$ of the retained residuals and their median absolute deviation
$\mathrm{MAD}=\mathrm{median}(|r-m|)$. Keep samples satisfying

$$
r\le m+\max(3.5\cdot1.4826\cdot\mathrm{MAD},4).
$$

All channels share the same inliers. Evaluate the fitted field over the image
and clip it to the RGB range. The gate measures the residual on **all of $K$**,
including points omitted from the fit. A high mean signals broad mismatch.
A high 90th percentile can catch localized mismatch even when the mean passes.

## Main matte

Let $d=\Delta E(I,F)$ and $\ell=1-\mathrm{smoothstep}(4,24,d)$. The likelihood
falls smoothly from full weight to zero. The implementation uses the 8-bit
field for the Lab comparison and retains the floating-point field for the gate
and blend.

Erode the core again to get seeds. Optional `--seeds` points use zero-based
`x,y` coordinates in the original image. Admit only points with $d\le6$.
Grow from all seeds through 8-connected pixels in $K$ or with $d<6$. Add
color-matched pixels with $d<6$ within the specified dilation of $K$, including
disconnected pockets. This union defines the main support.

Set the likelihood to zero outside the support. Apply a guided filter with
original lightness $L/100$ as guide, constrain the result to $[0,1]$, clamp
seed weights from below and trim the outer fringe. The guided filter uses
local linear fits to the guide so transitions follow leaf edges.

For $t=\mathrm{clip}((d-4)/(24-4),0,1)$, the smoothstep term is
$t^2(3-2t)$. Let $u=L/100$, $p$ be the supported likelihood and
$\langle\cdot\rangle$ a box mean with nearest-edge padding. The guided
filter estimates the local slope and intercept and averages them across
overlapping windows.

$$
q=\frac{\langle up\rangle-\langle u\rangle\langle p\rangle}
{\langle u^2\rangle-\langle u\rangle^2+\varepsilon},
\qquad b=\langle p\rangle-q\langle u\rangle,
\qquad a_{\mathrm{raw}}=\langle q\rangle u+\langle b\rangle.
$$

The core labeling, component-size test and repeated binary dilations and
erosions use axial neighbors. The two growth operations also allow diagonal
steps. This distinction affects narrow diagonal openings.

## Guarded gap recall

A dark patch between branches can remain after the open sky is smooth.
SMSP searches for two kinds of missed sky. Both candidate sets end at the
lowest row of $K$. This limit precedes dilation and filtering. The main matte
can extend below that row.

- **Leaf density** identifies small gaps with enough neighboring green pixels.
  Remove components exceeding the area limit.
- **Connected sky** starts from high-confidence sky or leaf-density support
  and grows through matching non-foliage pixels. Require the chroma limit
  $\sqrt{(\Delta a)^2+(\Delta b)^2}\le4$ on every step and on admitted pixels.
  These differences use the Lab color channels. The wider foliage window
  limits spill onto facades.

Dilate the union, intersect it with $d\le18$, multiply by $\ell$, and apply
the narrower guided filter to form $g$. Clip the result and trim its fringe.
The saved `--support` mask records the union **before** dilation. The saved
`--soft-matte` records $a$ and `--matte` records $\hat a$.

The implementation first rounds $C=B(1-a)+Fa$ to RGB bytes. For $a<1$,
the additional field weight is

$$
\beta=\frac{\hat a-a}{1-a},\qquad I'=C(1-\beta)+F\beta.
$$

Set $\beta=0$ at $a=1$. Update only pixels where $g>a$. This keeps $C$
byte-identical wherever recall adds no weight.

## Structure-aware base

In `full` mode, use the original Lab lightness as the guide for all operators.
Blend guided estimates of the Lab chroma channels with their original values
at strength $s_c$. For lightness, let $G_\sigma$ denote Gaussian blur,
$\nabla$ the gradient magnitude at $\sigma=1.2$ and $D=|L-G_2L|$. Attenuate
the low-frequency band with

$$
w=0.12+0.88\,e^{-(\nabla/2.2)^2}e^{-(D/2.5)^2},
\qquad L\leftarrow L-s_b\,w\,(G_8L-G_{48}L).
$$

Blend this lightness toward the self-guided estimate of the original $L/100$
scaled back to Lab units, with strength $s_m$. Convert the resulting Lab image
back to RGB. The base can change pixels outside the sky.

## Reference settings

Window sizes are side lengths in pixels. The filter parameter $\varepsilon$
applies to the normalized guide.

| Component | Settings |
| --- | --- |
| Core candidates | Blue ≥ red + 8, blue ≥ green + 2, luma > 110 |
| Minimum evidence | Erode 24 px, require 4,096 core pixels and 32 grid samples |
| Field fit | 8 px spacing, 3 IRLS rounds, clipping margin $\max(5.1891\,\mathrm{MAD},4)$ |
| Gate | Accept when mean ≤ 16 and p90 ≤ 30 |
| Main matte | Erode 3 px for seeds, clamp seeds to at least 0.995, dilate core 320 px for proximity, zero beyond 3 px from support |
| Main guided filter | Window 15, $\varepsilon=0.0006$ |
| Foliage | Green ≥ red + 6, green ≥ blue + 6, luma < 205 |
| Leaf density | $d\le12$, $a<0.5$, density ≥ 0.25 in 61 px, component area ≤ 60,000 px |
| Connected sky | Start at $a\ge0.9$ or leaf-density support, $d\le12$, chroma ≤ 4, admit $a<0.9$ with density ≥ 0.10 in 121 px |
| Recall matte | Dilate 6 px, $d\le18$, zero beyond 2 px, window 11, $\varepsilon=0.0004$ |
| Base strengths | $(s_c,s_b,s_m)=(0.75,0.82,0.22)$ |
| Base filters | Chroma window 13, $\varepsilon=0.0009$. Self-guided lightness window 7, $\varepsilon=0.0004$ |

## Ablations and the Park setup

`--hard-mask` thresholds the automatic main matte at 0.5. Pair it with
`--no-gap-recall` to compare binary and continuous weights before recall.
`--no-chroma-guard` removes the connected-sky chroma test. `--no-gate` bypasses
residual rejection while retaining the minimum sample requirements.

The Park study used a tuned hard mask, its eroded interior for $K$, five pocket
seeds, the structure-aware base and a main matte filter with window 11 and
$\varepsilon=0.0004$. The automatic threshold ablation uses a different mask.
Use the [published figures](../paper/figures/) for the Park comparisons and the
[acceptance protocol](ACCEPTANCE.md) for new images.
