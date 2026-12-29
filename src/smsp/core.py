"""Soft-matte sky purification, applicability checks and guarded gap recall."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations
import json
from numbers import Integral
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from . import ops

_NEIGHBORS = np.ones((3, 3), dtype=bool)


@dataclass
class PurificationResult:
    """Native-resolution arrays. The recall support precedes dilation and filtering."""

    image: np.ndarray
    matte: np.ndarray
    report: dict
    core: np.ndarray
    soft_matte: np.ndarray
    recall_support: np.ndarray


def fit_sky(
    rgb: np.ndarray, core: np.ndarray, *, gate: bool = True
) -> tuple[np.ndarray | None, dict]:
    """Fit and check the sky. Even a bypassed gate needs enough samples to fit."""
    count = int(core.sum())
    report = {
        "core_pixels": count,
        "residual_mean": None,
        "residual_p90": None,
        "gate": "skip",
        "reason": None,
    }
    if count < 4096:
        report["reason"] = "insufficient_core"
        return None, report
    if core[::8, ::8].sum() < 32:
        report["reason"] = "insufficient_grid_samples"
        return None, report
    field = ops.fit_quadratic_field(rgb, core)
    residual = np.linalg.norm(rgb[core] - field[core], axis=1)
    mean = float(residual.mean())
    p90 = float(np.percentile(residual, 90))
    report.update(residual_mean=mean, residual_p90=p90)
    if gate and (mean > 16 or p90 > 30):
        report.update(gate="reject", reason="high_rgb_residual")
        return None, report
    report["gate"] = "accept" if gate else "bypass"
    return field, report


def _main_matte(core, guide, distance, likelihood, seeds):
    seed = ndi.binary_erosion(core, iterations=3)
    accepted = 0
    for x, y in seeds:
        if distance[y, x] <= 6:
            seed[y, x] = True
            accepted += 1
    close = distance < 6
    support = ndi.binary_propagation(seed, mask=seed | core | close, structure=_NEIGHBORS)
    support |= ndi.binary_dilation(core, iterations=320) & close
    alpha = np.clip(ops.guided_filter(guide, likelihood * support, 15, 0.0006), 0, 1)
    alpha[seed] = np.maximum(alpha[seed], 0.995)
    alpha[~ndi.binary_dilation(support, iterations=3)] = 0
    return alpha, accepted


def _recall_support(rgb, core, alpha, distance, chroma, chroma_guard):
    """Build the two candidate sets before dilating either one."""
    foliage = ops.foliage_mask(rgb)
    lowest = int(np.flatnonzero(core.any(axis=1))[-1])
    candidates = (distance <= 12) & (np.arange(core.shape[0])[:, None] <= lowest)
    density = ndi.uniform_filter(foliage.astype(np.float32), size=61, mode="nearest")
    enclosed = candidates & (alpha < 0.5) & (density >= 0.25)
    labels, count = ndi.label(enclosed)
    if count:
        enclosed &= np.bincount(labels.ravel())[labels] <= 60_000

    # Apply the chroma limit to every step. An unchecked path could cross a
    # neutral object to reach unrelated sky-colored pixels on its far side.
    traversable = candidates & ~foliage
    if chroma_guard:
        traversable &= chroma <= 4
    start = ((alpha >= 0.9) | enclosed) & traversable
    reached = ndi.binary_propagation(start, mask=traversable, structure=_NEIGHBORS)
    density = ndi.uniform_filter(foliage.astype(np.float32), size=121, mode="nearest")
    connected = reached & (density >= 0.10) & (alpha < 0.9) & ~enclosed
    return enclosed, connected


def _add_recall(image, field, alpha, support, guide, likelihood, distance):
    """Apply only the additional field weight to the already quantized composite."""
    region = ndi.binary_dilation(support, iterations=6) & (distance <= 18)
    recall = np.clip(ops.guided_filter(guide, likelihood * region, 11, 0.0004), 0, 1)
    recall[~ndi.binary_dilation(region, iterations=2)] = 0
    active = recall > alpha  # Also excludes alpha == 1, so the denominator is positive.
    beta = (recall[active] - alpha[active]) / (1 - alpha[active])
    image[active] = ops.composite(image[active], field[active], beta)
    return np.maximum(alpha, recall)


def purify_sky_image(
    rgb: np.ndarray | Image.Image,
    *,
    mode: str = "sky-only",
    hard_mask: bool = False,
    gap_recall: bool = True,
    chroma_guard: bool = True,
    gate: bool = True,
    seeds: Iterable[tuple[int, int]] = (),
) -> PurificationResult:
    """Process an RGB image. Optional zero-based (x, y) seeds extend matte support.

    A skipped or rejected sky returns the chosen base and a zero matte. The
    default base preserves input bytes. Full mode cleans the entire frame first.
    The hard-mask ablation thresholds the main matte before optional recall.
    """
    if isinstance(rgb, Image.Image):
        rgb = np.asarray(rgb.convert("RGB"))
    if not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3:
        raise ValueError("Expected an H × W × 3 uint8 RGB array or a Pillow image")
    height, width, channels = rgb.shape
    if channels != 3 or not height or not width:
        raise ValueError("Expected a nonempty RGB image")
    if mode not in ("sky-only", "full"):
        raise ValueError("mode must be 'sky-only' or 'full'")
    seeds = tuple(seeds)
    for x, y in seeds:
        if not (
            isinstance(x, Integral) and isinstance(y, Integral)
            and 0 <= x < width and 0 <= y < height
        ):
            raise ValueError("Seeds must be integer (x, y) points inside the image")

    base = rgb if mode == "sky-only" else ops.structure_aware_base(rgb)
    core = ops.detect_sky_core(rgb)
    field, report = fit_sky(rgb, core, gate=gate)
    report.update(
        mode=mode, hard_mask=hard_mask, gap_recall=gap_recall, chroma_guard=chroma_guard,
        accepted_seeds=0, leaf_density_pixels=0, connected_sky_pixels=0, recall_pixels=0,
    )
    support = np.zeros_like(core)
    if field is None:
        zero = np.zeros(core.shape, dtype=np.float32)
        return PurificationResult(base.copy(), zero, report, core, zero, support)

    lab = ops.to_lab(rgb)
    guide = lab[..., 0] / 100
    # Match the 8-bit field used for CIE76 in the stress study. The fit and
    # compositing retain float precision.
    lab -= ops.to_lab(field.astype(np.uint8))
    distance = np.linalg.norm(lab, axis=2)
    likelihood = 1 - ops.smoothstep(4, 24, distance)
    alpha, report["accepted_seeds"] = _main_matte(core, guide, distance, likelihood, seeds)
    if hard_mask:
        alpha = (alpha >= 0.5).astype(np.float32)
    image = ops.composite(base, field, alpha)
    matte = alpha
    if gap_recall:
        chroma = np.hypot(lab[..., 1], lab[..., 2])
        enclosed, connected = _recall_support(rgb, core, alpha, distance, chroma, chroma_guard)
        support = enclosed | connected
        report.update(
            leaf_density_pixels=int(enclosed.sum()),
            connected_sky_pixels=int(connected.sum()),
            recall_pixels=int(support.sum()),
        )
        if support.any():
            matte = _add_recall(image, field, alpha, support, guide, likelihood, distance)
    return PurificationResult(image, matte, report, core, alpha, support)


def check_distinct_paths(*paths: str | Path | None) -> None:
    """Check paths before saving, including symbolic links and hard links."""
    resolved = [Path(p).resolve() for p in paths if p is not None]
    for first, second in combinations(resolved, 2):
        if first == second or (first.exists() and second.exists() and first.samefile(second)):
            raise ValueError("Use distinct paths for the input and each output")


def purify_sky_file(
    source: str | Path,
    output: str | Path,
    *,
    matte: str | Path | None = None,
    report: str | Path | None = None,
    **kwargs,
) -> PurificationResult:
    """Write a lossless RGB PNG with optional 8-bit matte PNG and JSON report."""
    check_distinct_paths(source, output, matte, report)
    if any(Path(p).suffix.lower() != ".png" for p in (output, matte) if p is not None):
        raise ValueError("Use .png for the output and matte to preserve pixel values")
    if report is not None and Path(report).suffix.lower() != ".json":
        raise ValueError("Use .json for the report")
    result = purify_sky_image(ops.load_rgb(source), **kwargs)
    for path in (output, matte, report):
        if path is not None:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result.image).save(output)
    if matte is not None:
        gray = np.rint(result.matte * 255).astype(np.uint8)
        Image.fromarray(gray).save(matte)
    if report is not None:
        Path(report).write_text(json.dumps(result.report, indent=2) + "\n", encoding="utf-8")
    return result
