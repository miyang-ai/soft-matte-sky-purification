"""Small generated RGB scenes exercise the full pipeline without a data download."""

import json

import numpy as np
import pytest
from PIL import Image

from smsp import ops
from smsp.core import fit_sky, purify_sky_file, purify_sky_image


SKY = (190, 205, 219)
LEAF = (37, 112, 39)


def solid_sky(height=220, width=420):
    return np.full((height, width, 3), SKY, dtype=np.uint8)


def test_quadratic_recovery_and_mottling():
    y, x = np.mgrid[-1:1:288j, -1:1:400j]
    gradient = 6 * y + x * y - 3 * x**2 + 2 * y**2
    target = np.array(SKY) + gradient[..., None]
    noise = 5 * np.sin(32 * x) * np.cos(11 * y)
    source = np.rint(target + noise[..., None]).astype(np.uint8)
    original = source.copy()
    result = purify_sky_image(source)
    assert result.report["gate"] == "accept"
    assert np.array_equal(source, original)
    inside = result.core
    assert np.abs(result.image[inside] - target[inside]).mean() < 0.6
    before = ops.midtone_band(ops.to_lab(source)[..., 0])
    after = ops.midtone_band(ops.to_lab(result.image)[..., 0])
    assert after[inside].std() < before[inside].std() / 2


def test_fit_resists_sparse_outliers():
    rgb = solid_sky()
    rgb[::40, ::40] = LEAF
    field = ops.fit_quadratic_field(rgb, np.ones(rgb.shape[:2], bool))
    np.testing.assert_allclose(field, solid_sky(), atol=1e-4)


def test_detector_prefers_top_components_then_largest_and_fills_holes():
    rgb = np.zeros((216, 352, 3), np.uint8)
    rgb[:72, :72] = SKY
    rgb[:72, -72:] = SKY
    rgb[27:45, 27:45] = 0
    rgb[88:, 72:-72] = SKY
    core = ops.detect_sky_core(rgb)
    assert core[36, 36] and core[36, -36] and not core[150, 140]
    assert core[24, 24] and not core[23, 24]
    rgb[0] = 0
    core = ops.detect_sky_core(rgb)
    assert core[150, 140] and not core[36, 36]


@pytest.mark.parametrize("rgb", [solid_sky(110, 110), np.full((144, 144, 3), (23, 52, 107), np.uint8)])
def test_small_or_dark_core_skips(rgb):
    result = purify_sky_image(rgb)
    assert result.report["gate"] == "skip"
    assert result.report["core_pixels"] < 4096
    assert result.report["residual_mean"] is None
    assert not result.matte.any()
    np.testing.assert_array_equal(result.image, rgb)


def test_undersampled_core_skips_even_with_many_pixels():
    rgb = solid_sky(80, 1100)
    core = np.zeros(rgb.shape[:2], bool)
    core[1:6] = True
    field, report = fit_sky(rgb, core)
    assert field is None and report["gate"] == "skip"
    assert report["core_pixels"] >= 4096


@pytest.mark.parametrize("failure", ["mean", "p90"])
def test_gate_rejects_each_residual_independently(failure):
    rgb = solid_sky()
    rng = np.random.default_rng(17)
    if failure == "mean":
        rgb = (rgb + rng.choice([-11, 11], rgb.shape[:2])[..., None]).astype(np.uint8)
    else:
        rgb[rng.random(rgb.shape[:2]) < 0.14] -= 24
    result = purify_sky_image(rgb)
    assert (result.report["residual_mean"] > 16) == (failure == "mean")
    assert (result.report["residual_p90"] > 30) == (failure == "p90")
    assert result.report["gate"] == "reject"
    assert not result.matte.any()
    np.testing.assert_array_equal(result.image, rgb)
    forced = purify_sky_image(rgb, gate=False)
    assert forced.report["gate"] == "bypass" and forced.matte.any()


def test_full_mode_returns_the_base_on_skip():
    rgb = np.random.default_rng(41).integers(0, 100, (96, 192, 3), dtype=np.uint8)
    result = purify_sky_image(rgb, mode="full")
    assert result.report["gate"] == "skip" and not result.matte.any()
    np.testing.assert_array_equal(result.image, ops.structure_aware_base(rgb))
    assert not np.array_equal(result.image, rgb)


def test_soft_foliage_transition_vs_hard_threshold():
    rgb = solid_sky()
    rgb[120:] = LEAF
    # A narrow fringe of sky mixed with leaves, with a darker foreground below it.
    rgb[116:120] = (173, 194, 199)
    rgb[112:116] = (181, 199, 209)
    soft = purify_sky_image(rgb, gap_recall=False)
    hard = purify_sky_image(rgb, gap_recall=False, hard_mask=True)
    assert soft.report["gate"] == "accept"
    assert np.any((soft.matte > 0.05) & (soft.matte < 0.95))
    assert np.abs(np.diff(soft.matte[:, 100])).max() < np.abs(np.diff(hard.matte[:, 100])).max()
    np.testing.assert_array_equal(hard.matte, soft.matte >= 0.5)
    assert np.all(soft.matte[140:] == 0)


def test_gap_recall_protects_white_object_and_respects_row_limit():
    rgb = solid_sky()
    rgb[40:, 120:150] = LEAF
    # Close to foliage in the wide window but outside the small-gap test.
    rgb[80:, 184:208] = 205
    rgb[40:, 300:385] = LEAF
    rgb[100:124, 330:354] = (170, 185, 199)
    rgb[205:216, 330:354] = (170, 185, 199)
    soft = purify_sky_image(rgb, gap_recall=False)
    guarded = purify_sky_image(rgb)
    unguarded = purify_sky_image(rgb, chroma_guard=False)
    assert guarded.recall_support[112, 342]
    assert not guarded.recall_support[210, 342]
    assert guarded.matte[112, 342] > soft.matte[112, 342]
    assert unguarded.recall_support[120, 192] and not guarded.recall_support[120, 192]
    np.testing.assert_array_equal(guarded.image[120, 192], rgb[120, 192])
    assert not np.array_equal(unguarded.image[120, 192], rgb[120, 192])
    unchanged = guarded.matte == guarded.soft_matte
    assert unchanged.any() and (~unchanged).any()
    np.testing.assert_array_equal(guarded.image[unchanged], soft.image[unchanged])
    previous = guarded.soft_matte[~unchanged]
    assert np.any(previous > 0)
    beta = (guarded.matte[~unchanged] - previous) / (1 - previous)
    field = ops.fit_quadratic_field(rgb, guarded.core)
    expected = ops.composite(soft.image[~unchanged], field[~unchanged], beta)
    np.testing.assert_array_equal(guarded.image[~unchanged], expected)
    outside = guarded.matte == 0
    assert outside.any()
    np.testing.assert_array_equal(guarded.image[outside], rgb[outside])


def test_optional_seed_in_remote_pocket_checks_color():
    rgb = np.zeros((192, 640, 3), np.uint8)
    rgb[:, :160] = SKY
    rgb[64:128, 560:624] = SKY
    auto = purify_sky_image(rgb)
    seeded = purify_sky_image(rgb, seeds=[(600, 80), (300, 80)])
    assert auto.matte[80, 600] == 0 and seeded.matte[80, 600] >= 0.995
    assert seeded.matte[80, 300] == 0
    assert seeded.report["accepted_seeds"] == 1


def test_file_api_png_and_json(tmp_path):
    rgb = solid_sky()
    rgb[150:] = LEAF
    source = tmp_path / "input.png"
    output = tmp_path / "results" / "purified.png"
    matte, report = tmp_path / "matte.png", tmp_path / "report.json"
    Image.fromarray(rgb).save(source)
    result = purify_sky_file(source, output, matte=matte, report=report)
    assert json.loads(report.read_text()) == result.report
    np.testing.assert_array_equal(ops.load_rgb(output), result.image)
    with Image.open(matte) as gray:
        assert gray.mode == "L"
        np.testing.assert_array_equal(np.asarray(gray), np.rint(result.matte * 255))


def test_file_api_preserves_source_on_path_errors(tmp_path):
    source = tmp_path / "input.png"
    Image.fromarray(solid_sky()).save(source)
    original = source.read_bytes()
    alias = tmp_path / "alias.png"
    alias.hardlink_to(source)
    output = tmp_path / "output.png"
    for path in (source, alias, tmp_path / "output.jpg"):
        with pytest.raises(ValueError):
            purify_sky_file(source, path)
    with pytest.raises(ValueError):
        purify_sky_file(source, output, matte=output)
    assert not output.exists() and source.read_bytes() == original


def test_bad_inputs_are_rejected():
    with pytest.raises(ValueError):
        purify_sky_image(solid_sky(), mode="unknown")
    with pytest.raises(ValueError):
        purify_sky_image(np.zeros((90, 180)))
    with pytest.raises(ValueError):
        purify_sky_image(solid_sky(), seeds=[(-1, 50)])
