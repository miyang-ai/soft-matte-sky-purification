"""Boundary-aware measurements on aligned, decoded RGB bytes."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

from . import ops
from .core import check_distinct_paths, fit_sky


def _weights(values, shape):
    a = np.asarray(values)
    if a.shape != shape:
        raise ValueError("Masks must be single-channel and match the source dimensions")
    if a.dtype == np.uint8:
        return a.astype(np.float32) / 255
    if a.dtype.kind not in "fb" or not np.isfinite(a).all() or a.min() < 0 or a.max() > 1:
        raise ValueError("Use a byte mask, boolean mask or finite weights in [0, 1]")
    return a.astype(np.float32, copy=False)


def _edge_retention(before, after, percent):
    g = ndi.gaussian_gradient_magnitude(before, 1.2)
    strong = g >= np.percentile(g, 100 - percent)
    denominator = g[strong].sum(dtype=np.float64)
    if not denominator:
        return None
    h = ndi.gaussian_gradient_magnitude(after, 1.2)
    return float(h[strong].sum(dtype=np.float64) / denominator)


def _gap_metrics(before, after, gaps, soft):
    # Keep both sets fixed across variants, even if the output changes sky color.
    nearby = ndi.binary_dilation(gaps, iterations=60) & ~gaps & (soft >= .98)

    def difference(lab):
        if not nearby.any():
            return None
        a = lab[gaps].mean(axis=0, dtype=np.float64)
        b = lab[nearby].mean(axis=0, dtype=np.float64)
        return float(np.linalg.norm(a - b))

    return dict(pixels=int(gaps.sum()), open_pixels=int(nearby.sum()),
                delta_e_before=difference(before), delta_e_after=difference(after))


def _rim_metrics(before, after, rim):
    def mean(arr):
        return float(arr.mean(dtype=np.float64)) if arr.size else None

    left, right = before[rim], after[rim]
    return dict(pixels=len(left), mean_L_before=mean(left[:, 0]), mean_L_after=mean(right[:, 0]),
                mean_b_before=mean(left[:, 2]), mean_b_after=mean(right[:, 2]),
                mean_delta_e=mean(np.linalg.norm(left - right, axis=1)))


def audit_sky_arrays(source, result, matte, *, rim=None, gaps=None, soft_matte=None,
                     edge_percent=10, board=None) -> dict:
    """Measure a pair using fixed masks. The gate is independently tested on source.

    Supply a pre-recall soft matte for the open-sky reference when comparing
    gap variants. Optional rim and gap masks select *evaluation* pixels.
    Undefined measurements are None, including the drop from a zero baseline.
    """
    source, result = np.asarray(source), np.asarray(result)
    if (source.dtype != np.uint8 or result.dtype != np.uint8 or not source.size
            or source.ndim != 3 or source.shape[-1] != 3 or source.shape != result.shape):
        raise ValueError("Expected aligned, nonempty H x W x 3 uint8 RGB images")
    if edge_percent not in (10, 15):
        raise ValueError("Use the strongest 10 or 15 percent of gradients")
    shape = source.shape[:2]
    a = _weights(matte, shape)
    soft = a if soft_matte is None else _weights(soft_matte, shape)
    if gaps is not None:
        gaps = _weights(gaps, shape) >= .5
    if rim is not None:
        rim = _weights(rim, shape) >= .5

    field, report = fit_sky(source, ops.detect_sky_core(source))
    del field
    before, after = ops.to_lab(source), ops.to_lab(result)
    region = ndi.binary_erosion(a >= .90, iterations=96)
    m0 = m1 = None
    if region.any():
        m0, m1 = (float(ops.midtone_band(lab[..., 0])[region].std(dtype=np.float64))
                  for lab in (before, after))
    outside = a < .01
    changed = (source != result).any(axis=2)
    count = int(outside.sum())
    outside_changed = int((changed & outside).sum())
    report.update(
        mottling_pixels=int(region.sum()), mottling_before=m0, mottling_after=m1,
        mottling_reduction_pct=100 * (1 - m1 / m0) if m0 else None,
        edge_percent=edge_percent, edge_retention=_edge_retention(before[..., 0], after[..., 0], edge_percent),
        outside_matte_pixels=count, outside_matte_changed=outside_changed,
        outside_matte_change_rate=outside_changed / count if count else None,
        changed_pixels=int(changed.sum()), changed_at_zero=int((changed & (a == 0)).sum()),
    )
    if rim is not None:
        report["rim"] = _rim_metrics(before, after, rim)
    if gaps is not None:
        report["gaps"] = _gap_metrics(before, after, gaps, soft)
    if board is not None:
        build_board(source, result, a, board, rim=rim, gaps=gaps)
    return report


def _mask_file(path):
    if path is None:
        return None
    with Image.open(path) as im:
        if im.mode not in ("1", "L"):
            raise ValueError("Use a grayscale PNG for each mask")
        return np.asarray(im)


def audit_sky_files(source, result, matte, *, rim=None, gaps=None, soft_matte=None,
                    edge_percent=10, board=None) -> dict:
    """Decode aligned files, read saved matte bytes and return JSON-ready diagnostics."""
    if board is not None:
        for path in (source, result, matte, rim, gaps, soft_matte):
            check_distinct_paths(path, board)
    return audit_sky_arrays(ops.load_rgb(source), ops.load_rgb(result), _mask_file(matte),
                            rim=_mask_file(rim), gaps=_mask_file(gaps), soft_matte=_mask_file(soft_matte),
                            edge_percent=edge_percent, board=board)


def build_board(source, result, matte, path, *, rim=None, gaps=None):
    """Show native colors, a single shared stretch, blend weights and changed bytes."""
    path = Path(path)
    if path.suffix.lower() != ".png":
        raise ValueError("Use a .png path for the board")
    path.parent.mkdir(parents=True, exist_ok=True)
    h, w = source.shape[:2]
    scale = min(1, 680 / w, 520 / h)
    size = max(1, round(w * scale)), max(1, round(h * scale))
    cell = max(320, size[0])
    stride = size[1] + 44
    canvas = Image.new("RGB", (2 * cell + 48, stride * 3 + 20), "#101d2c")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=16)
    black = np.percentile(source, 42, axis=(0, 1))
    palette = np.array([[13, 25, 53], [28, 124, 167], [77, 215, 195], [255, 236, 139]])
    lut = np.stack([np.interp(np.linspace(0, 3, 256), np.arange(4), c)
                    for c in palette.T], axis=-1).astype(np.uint8)

    def panel(index, label, data):
        x, y = 16 + (index % 2) * (cell + 16), 12 + (index // 2) * stride
        draw.text((x, y), label, fill="#ecf8ff", font=font)
        image = Image.fromarray(data)
        if size != (w, h):
            image = image.resize(size, Image.Resampling.LANCZOS)
        canvas.paste(image, (x + (cell - size[0]) // 2, y + 26))

    panel(0, "Input", source)
    panel(1, "Output", result)
    panel(2, "Input  /  shared stretch", ops.levels_stretch(source, black))
    panel(3, "Output  /  shared stretch", ops.levels_stretch(result, black))
    panel(4, "Matte  /  navy 0 to yellow 1", lut[np.rint(matte * 255).astype(np.uint8)])
    overlay = source // 3
    overlay[(source != result).any(axis=2)] = (238, 241, 245)
    label = "Changes in white"
    if rim is not None and rim.any():
        overlay[rim] = (100, 248, 243)
        label += "  /  rim in cyan"
    if gaps is not None and gaps.any():
        overlay[gaps] = (255, 96, 178)
        label += "  /  gaps in pink"
    panel(5, label, overlay)
    canvas.save(path)
