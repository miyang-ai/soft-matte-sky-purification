"""Controlled recovery on procedural scenes using the paper's paired protocol.

The three small scenes here are generated locally. Their scores describe this
run only. The publication used different, generated source images for Table 4.
"""

import hashlib
from itertools import product

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

from . import ops
from .core import purify_sky_image

SCENES = ("park", "city_sky", "lake")
SCALES = (8, 16, 32, 48)
STRENGTHS = (0.06, 0.12, 0.20)


def _scene(name: str) -> np.ndarray:
    """Draw a sky gradient and high-contrast structures for edge measurements."""
    y, x = np.indices((176, 256))
    u, v = x / 255, y / 175
    if name == "park":
        skyline = 116 + 9 * np.cos(x / 14) + 4 * np.cos(x / 3)
        leaves = (x * 7 + y * 17) % 29
        ground = np.stack([48 + leaves, 82 + leaves * 2, 32 + leaves], axis=-1)
        ground[(x % 34 < 4) & (y > 136)] = [78, 54, 34]
        color = (145, 187, 224)
    elif name == "city_sky":
        skyline = 96 + (x // 23 * 17) % 45
        wall = 80 + (x // 23 * 29) % 50
        ground = np.stack([wall + 10, wall + 6, wall], axis=-1)
        ground[(x % 23 % 8 < 5) & (y % 9 < 5)] = [39, 51, 64]
        color = (156, 196, 227)
    elif name == "lake":
        skyline = 98 + np.abs((x + 24) % 76 - 38) * 0.7
        wave = 14 * np.sin(1.7 * y + np.sin(x / 12))
        ground = np.stack([70 + wave, 101 + wave, 114 + wave], axis=-1)
        ground[y < 130] = [53, 79, 63]
        color = (135, 184, 219)
    else:
        raise ValueError(f"Unknown scene: {name}")

    drift = 6 * u + 32 * v + 8 * u * v - 5 * u**2 + 6 * v**2
    sky = color + drift[..., None] * np.array([1.0, 0.7, 0.35])
    sky += (1.5 * np.sin(x / 11 + y / 17))[..., None]
    return np.where((y < skyline)[..., None], sky, ground).astype(np.uint8)


def _target(source: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    core = ops.detect_sky_core(source)
    field = ops.fit_quadratic_field(source, core)
    target = source.copy()
    target[core] = field[core]
    return target, core


def _seed(scene: str, scale: int, strength: float) -> int:
    """Assign each pair a stable seed independent of execution order."""
    key = f"20261004:{scene}:{scale}:{strength}".encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:4], "big")


def _blur(image: np.ndarray, sigma: float) -> np.ndarray:
    return np.asarray(Image.fromarray(image).filter(ImageFilter.GaussianBlur(sigma)))


def _corrupt(
    target: np.ndarray, core: np.ndarray, scale: int, strength: float, seed: int
) -> np.ndarray:
    rng = np.random.default_rng(seed)

    def noise(sigma: float) -> np.ndarray:
        # Match the experiment's 8-bit Pillow blur before standardization.
        values = rng.normal(size=core.shape).astype(np.float32)
        low, span = values.min(), np.ptp(values)
        encoded = ((values - low) / span * 255).astype(np.uint8)
        smooth = _blur(encoded, sigma).astype(np.float32) / 255 * span + low
        smooth -= smooth.mean()
        return smooth / max(smooth.std(), 1e-6)

    level = noise(scale / 2.5) * (strength * 24)
    tint = noise(scale / 3) * strength * 3
    delta = np.stack([level + tint, level, level - tint], axis=-1)
    item = target.copy()
    item[core] = np.clip(target[core] + delta[core], 0, 255)
    return item


def _guided(image: np.ndarray) -> np.ndarray:
    lab = ops.to_lab(image)
    guide = lab[..., 0] / 100
    for channel in range(3):
        lab[..., channel] = ops.guided_filter(guide, lab[..., channel], 49, 0.004)
    return ops.from_lab(lab)


def _deband(image: np.ndarray) -> np.ndarray:
    """Debanding baseline inspired by Tu et al., with a local RGB step test."""
    smooth = ndimage.uniform_filter(image.astype(np.float32), size=(33, 33, 1))
    flat = np.max(np.abs(smooth - image), axis=-1) <= 16
    return np.where(flat[..., None], np.rint(smooth), image).astype(np.uint8)


def _gradient(rgb: np.ndarray) -> np.ndarray:
    r, g, b = np.moveaxis(rgb.astype(np.float32), -1, 0)
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return np.hypot(*np.gradient(luma))


def _metrics(
    target: np.ndarray, corrupted: np.ndarray, core: np.ndarray, outputs: dict[str, np.ndarray]
) -> dict[str, dict[str, float]]:
    """Keep the target core and the target's strong edges fixed across methods."""
    before = np.abs(corrupted.astype(np.int16) - target)[core].mean()
    edge = _gradient(target)
    strong = edge >= np.percentile(edge, 90)
    reference = edge[strong].sum()
    scores = {}
    for name, result in outputs.items():
        after = np.abs(result.astype(np.int16) - target)
        # On the complement the target and input are byte-identical.
        outside = after[~core]
        scores[name] = {
            "flat_error_reduction": float(1 - after[core].mean() / before),
            "complement_mae": float(outside.mean() / 255),
            "edge_retention": float(_gradient(result)[strong].sum() / reference),
            "changed_outside_core": float(np.any(outside > 1, axis=-1).mean()),
        }
    return scores


def _methods(image: np.ndarray, scale: int) -> dict[str, np.ndarray]:
    """Only the corrupted image and the injection scale reach the methods."""
    return {
        "gaussian": _blur(image, scale / 2),
        "guided": _guided(image),
        "debanding": _deband(image),
        "smsp_full": purify_sky_image(image, mode="full").image,
        "smsp": purify_sky_image(image, mode="sky-only").image,
    }


def run_benchmark() -> dict:
    """Measure all five methods on each pair and return unweighted means."""
    pairs = []
    for scene in SCENES:
        target, core = _target(_scene(scene))
        for scale, strength in product(SCALES, STRENGTHS):
            seed = _seed(scene, scale, strength)
            image = _corrupt(target, core, scale, strength, seed)
            scores = _metrics(target, image, core, _methods(image, scale))
            pairs.append(
                {
                    "scene": scene,
                    "scale": scale,
                    "strength": strength,
                    "seed": seed,
                    "metrics": scores,
                }
            )

    summary = {
        name: {
            key: float(np.mean([p["metrics"][name][key] for p in pairs]))
            for key in metrics
        }
        for name, metrics in pairs[0]["metrics"].items()
    }
    return {
        "dataset": "procedural",
        "pair_count": len(pairs),
        "scales": list(SCALES),
        "strengths": list(STRENGTHS),
        "summary": summary,
        "pairs": pairs,
    }
