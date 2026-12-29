"""Checks for the synthetic paired protocol independent of the paper's scores."""

import itertools
import json

import numpy as np
import pytest

from smsp import benchmark, ops


@pytest.mark.parametrize("scene", ["park", "city_sky", "lake"])
def test_controlled_target_and_corruption(scene):
    source = benchmark._scene(scene)
    core = ops.detect_sky_core(source)
    assert core.sum() >= 4096 and (~core).any()
    target, mask = benchmark._target(source)
    np.testing.assert_array_equal(mask, core)
    np.testing.assert_array_equal(target[~core], source[~core])
    field = ops.fit_quadratic_field(source, core)
    np.testing.assert_array_equal(target[core], field[core].astype(np.uint8))

    seeds = set()
    for scale, strength in itertools.product(benchmark.SCALES, benchmark.STRENGTHS):
        seed = benchmark._seed(scene, scale, strength)
        seeds.add(seed)
        image = benchmark._corrupt(target, mask, scale, strength, seed)
        np.testing.assert_array_equal(image[~mask], source[~mask])
        assert np.any(image[mask] != target[mask])
    assert len(seeds) == 12


def test_metrics_use_a_fixed_core_and_a_strict_one_level_threshold():
    target = np.zeros((10, 10, 3), dtype=np.uint8)
    target[5:] = 128
    core = np.zeros(target.shape[:2], dtype=bool)
    core[:5] = True
    corrupted = target.copy()
    corrupted[core] += 8
    result = target.copy()
    result[core] += 2
    result[5:] -= 1
    result[5, 1, 2] -= 1
    measured = benchmark._metrics(target, corrupted, core, {"exact": target, "shift": result})
    assert measured["exact"] == {
        "flat_error_reduction": 1.0,
        "complement_mae": 0.0,
        "edge_retention": 1.0,
        "changed_outside_core": 0.0,
    }
    scores = measured["shift"]
    assert scores["flat_error_reduction"] == pytest.approx(0.75)
    assert scores["complement_mae"] == pytest.approx(151 / (150 * 255))
    assert scores["changed_outside_core"] == pytest.approx(1 / 50)


def test_deband_preserves_large_steps_and_smooths_small_steps():
    image = np.zeros((64, 128, 3), dtype=np.uint8)
    image[:, 64:] = 220
    image[30, 30] = 7
    result = benchmark._deband(image)
    assert (result[30, 30] < 7).all()
    np.testing.assert_array_equal(result[:, 60:68], image[:, 60:68])


def test_benchmark_uses_actual_pair_means_and_is_repeatable(monkeypatch):
    assert benchmark.SCALES == (8, 16, 32, 48)
    assert benchmark.STRENGTHS == (0.06, 0.12, 0.20)
    monkeypatch.setattr(benchmark, "SCALES", (16,))
    monkeypatch.setattr(benchmark, "STRENGTHS", (0.12,))
    report = benchmark.run_benchmark()
    assert json.loads(json.dumps(report, allow_nan=False)) == benchmark.run_benchmark()
    assert report["pair_count"] == len(report["pairs"]) == 3
    assert report["dataset"] == "procedural"
    summary = report["summary"]
    assert set(summary) == {"gaussian", "guided", "debanding", "smsp", "smsp_full"}
    for method, scores in summary.items():
        for metric, value in scores.items():
            observed = [p["metrics"][method][metric] for p in report["pairs"]]
            assert value == pytest.approx(np.mean(observed), abs=1e-6)
    assert summary["smsp"]["flat_error_reduction"] > 0
    assert summary["smsp"]["edge_retention"] > summary["gaussian"]["edge_retention"]
