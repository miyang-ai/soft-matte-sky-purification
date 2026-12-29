"""Image operators for SMSP. RGB is in 8-bit units, Lab uses D65 and L in [0, 100]."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color


def load_rgb(path: str | Path) -> np.ndarray:
    """Decode at the stored pixel dimensions without rotating or resampling."""
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def to_lab(rgb: np.ndarray) -> np.ndarray:
    return color.rgb2lab(rgb.astype(np.float32) / 255.0)


def from_lab(lab: np.ndarray) -> np.ndarray:
    return np.rint(color.lab2rgb(lab) * 255).astype(np.uint8)


def delta_e(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """CIE76 distance between two sRGB arrays."""
    return np.linalg.norm(to_lab(first) - to_lab(second), axis=-1)


def guided_filter(guide: np.ndarray, source: np.ndarray, window: int, eps: float) -> np.ndarray:
    """Fit a local line to a scalar signal using normalized lightness as guide."""
    def box(values: np.ndarray) -> np.ndarray:
        return ndi.uniform_filter(values, size=window, mode="nearest")

    mean_g, mean_s = box(guide), box(source)
    variance = box(guide * guide) - mean_g * mean_g
    covariance = box(guide * source) - mean_g * mean_s
    slope = covariance / (variance + eps)
    return box(slope) * guide + box(mean_s - slope * mean_g)


def smoothstep(low: float, high: float, values: np.ndarray) -> np.ndarray:
    t = np.clip((values - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def midtone_band(lightness: np.ndarray) -> np.ndarray:
    """Return G₈L − G₄₈L in Lab lightness units."""
    return ndi.gaussian_filter(lightness, 8) - ndi.gaussian_filter(lightness, 48)


def structure_weight(lightness: np.ndarray) -> np.ndarray:
    detail = lightness - ndi.gaussian_filter(lightness, 2)
    gradient = ndi.gaussian_gradient_magnitude(lightness, 1.2)
    flatness = np.exp(-((gradient / 2.2) ** 2)) * np.exp(-((detail / 2.5) ** 2))
    return 0.12 + 0.88 * flatness


def structure_aware_base(
    rgb: np.ndarray, strengths: tuple[float, float, float] = (0.75, 0.82, 0.22)
) -> np.ndarray:
    """Whole-frame base from Appendix A. All filters use the original guide."""
    s_c, s_b, s_m = strengths
    lab = to_lab(rgb)
    lightness = lab[..., 0]
    guide = lightness / 100.0
    for component in (lab[..., 1], lab[..., 2]):
        component += s_c * (guided_filter(guide, component, 13, 0.0009) - component)
    lightness -= midtone_band(lightness) * structure_weight(lightness) * s_b
    micro = guided_filter(guide, guide, 7, 0.0004) * 100.0
    lightness += s_m * (micro - lightness)
    return from_lab(lab)


def _channels(rgb: np.ndarray):
    # Promote *before* threshold arithmetic to avoid wraparound near white.
    r, g, b = np.moveaxis(rgb.astype(np.float32), -1, 0)
    return r, g, b, 0.299 * r + 0.587 * g + 0.114 * b


def detect_sky_core(rgb: np.ndarray, erode: int = 24) -> np.ndarray:
    """Fill and erode top-connected bright blue regions, falling back to the largest."""
    r, g, b, luma = _channels(rgb)
    candidate = (b >= r + 8) & (b >= g + 2) & (luma > 110)
    labels, count = ndi.label(candidate)
    if not count:
        return candidate
    selected = np.zeros(count + 1, dtype=bool)
    selected[labels[0]] = True
    selected[0] = False
    if not selected.any():
        sizes = np.bincount(labels.ravel())
        selected[1 + np.argmax(sizes[1:])] = True
    filled = ndi.binary_fill_holes(selected[labels])
    return ndi.binary_erosion(filled, iterations=erode) if erode else filled


def foliage_mask(rgb: np.ndarray) -> np.ndarray:
    r, g, b, luma = _channels(rgb)
    return (g >= r + 6) & (g >= b + 6) & (luma < 205)


def fit_quadratic_field(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Fit a shared inlier set for three RGB channels on the 8 px sampling grid."""
    height, width = mask.shape
    sampled = mask[::8, ::8]
    if sampled.sum() < 32:
        raise ValueError("A sky fit requires at least 32 samples on the 8 px grid")
    nx = np.arange(width) / max(width - 1, 1) * 2.0 - 1.0
    ny = np.arange(height) / max(height - 1, 1) * 2.0 - 1.0
    rows, columns = sampled.nonzero()
    x, y = nx[columns * 8], ny[rows * 8]
    design = np.column_stack((np.ones_like(x), x, y, x * y, x * x, y * y))
    values = rgb[::8, ::8][sampled].astype(np.float64)
    keep = np.ones(len(x), dtype=bool)
    for _ in range(3):
        coefficients = np.linalg.lstsq(design[keep], values[keep], rcond=None)[0]
        residual = np.linalg.norm(values - design @ coefficients, axis=1)
        median = np.median(residual[keep])
        mad = np.median(np.abs(residual[keep] - median))
        keep = residual <= median + max(3.5 * 1.4826 * mad, 4.0)

    # A full 4K × six-term double-precision design would consume hundreds of MB.
    field = np.empty((height, width, 3), dtype=np.float32)
    for start in range(0, height, 128):
        block = slice(start, start + 128)
        x, y = np.broadcast_arrays(nx, ny[block, None])
        basis = np.stack((np.ones_like(x), x, y, x * y, x * x, y * y), axis=-1)
        field[block] = np.clip(basis @ coefficients, 0, 255)
    return field


def composite(base: np.ndarray, field: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Blend in sRGB and quantize to RGB bytes."""
    a = alpha[..., None]
    return np.clip(np.rint(base * (1 - a) + field * a), 0, 255).astype(np.uint8)


def levels_stretch(rgb: np.ndarray, black_point: np.ndarray | None = None) -> np.ndarray:
    """Diagnostic only. Reuse the input's per-channel black point on both images."""
    if black_point is None:
        black_point = np.percentile(rgb, 42, axis=(0, 1))
    black = np.asarray(black_point, dtype=np.float32)
    scaled = (rgb - black) / np.maximum(255 - black, 1e-6)
    return (np.clip(scaled, 0, 1) * 255).astype(np.uint8)
