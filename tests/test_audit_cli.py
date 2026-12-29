"""Exercise the installed interface semantics with generated, native-size PNGs."""

import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest
from scipy import ndimage

from smsp import audit_sky_arrays, audit_sky_files
from smsp.ops import to_lab


def cli(*arguments, status=0):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    process = subprocess.run([sys.executable, "-m", "smsp.cli", *arguments],
                             capture_output=True, text=True, env=env)
    assert process.returncode == status, process.stderr
    if status:
        assert "Traceback" not in process.stderr
        return process.stderr
    return json.loads(process.stdout)


def scene():
    y, x = np.indices((320, 448))
    noise = np.rint(5 * np.sin(x / 11) * np.cos(y / 12)).astype(int)
    sky = (noise[..., None] + [162, 198, 235]).astype(np.uint8)
    sky[267:] = [30, 95, 35]
    sky[220:, 350:360] = [65, 80, 78]
    return sky


def test_unchanged_empty_regions_and_exact_byte_changes():
    rgb = np.zeros((32, 96, 3), np.uint8)
    matte = np.zeros(rgb.shape[:2], np.uint8)
    result = rgb.copy()
    result[0, 0, 2] = 1
    matte[0, 0] = 2
    matte[0, 1] = 3
    report = audit_sky_arrays(rgb, result, matte)
    assert report["outside_matte_change_rate"] == pytest.approx(1 / (matte.size - 1))
    assert report["mottling_before"] is report["mottling_after"] is None
    assert report["gate"] == "skip" and report["residual_p90"] is None
    assert report["edge_retention"] is None
    json.dumps(report, allow_nan=False)


def test_fixed_rim_and_gap_regions():
    rgb = scene()
    matte = np.ones(rgb.shape[:2])
    gaps = np.zeros_like(matte, bool)
    gaps[90:100, 150:160] = True
    rim = np.roll(gaps, 20, axis=1)
    output = rgb.copy()
    output[gaps | rim] = [130, 150, 182]
    m = audit_sky_arrays(rgb, output, matte, gaps=gaps, rim=rim, edge_percent=15)
    assert m["gaps"]["pixels"] == 100
    assert m["gaps"]["delta_e_after"] > m["gaps"]["delta_e_before"]
    assert m["rim"]["mean_L_before"] == pytest.approx(to_lab(rgb)[rim, 0].mean(), rel=1e-5)
    assert m["rim"]["mean_L_after"] < m["rim"]["mean_L_before"]
    report = audit_sky_arrays(rgb, output, matte, gaps=gaps, soft_matte=matte * 0)
    assert report["gaps"]["delta_e_after"] is None


def test_alignment_and_units():
    rgb = scene()
    a = np.zeros(rgb.shape[:2])
    for invalid in (a[:, :-1], a - 1, a + np.nan, rgb):
        with pytest.raises(ValueError):
            audit_sky_arrays(rgb, rgb, invalid)
    with pytest.raises(ValueError):
        audit_sky_arrays(rgb, rgb[:-1], a)


def test_cli_round_trip(tmp_path):
    source = tmp_path / "source.png"
    Image.fromarray(scene()).save(source)
    out = tmp_path / "nested"
    result, matte, board = (out / s for s in ("result.png", "matte.png", "board.png"))
    support, soft = out / "gaps.png", out / "soft.png"
    run = cli("purify", "--input", source, "--output", result, "--matte", matte,
              "--report", out / "run.json", "--board", board, "--seeds", "100,100",
              "--support", support, "--soft-matte", soft)
    assert run == json.loads((out / "run.json").read_text())
    assert run["gate"] == "accept"
    assert Image.open(board).width > Image.open(source).width
    for path in (matte, soft, support):
        assert Image.open(path).mode == "L"
    args = ["audit", "--input", source, "--output", result, "--matte", matte,
            "--report", out / "audit.json", "--board", out / "audit.png"]
    report = cli(*args, "--gaps", support, "--soft-matte", soft)
    assert report == json.loads((out / "audit.json").read_text())
    assert report == audit_sky_files(source, result, matte, gaps=support, soft_matte=soft)
    assert report["gate"] == "accept" and report["residual_p90"] <= 30
    assert report["mottling_before"] > report["mottling_after"]
    assert report["mottling_reduction_pct"] > 0
    grad = ndimage.gaussian_gradient_magnitude(to_lab(scene())[..., 0], sigma=1.2)
    new_grad = ndimage.gaussian_gradient_magnitude(to_lab(np.array(Image.open(result)))[..., 0], sigma=1.2)
    strong = grad >= np.percentile(grad, 90)
    assert report["edge_retention"] == pytest.approx(new_grad[strong].sum() / grad[strong].sum())
    # Small positive weights can still shift a high-contrast byte at an edge.
    saved = np.array(Image.open(matte)) / 255
    changed = (scene() != np.array(Image.open(result))).any(axis=2)
    assert report["outside_matte_change_rate"] == pytest.approx(changed[saved < .01].mean())
    assert report["changed_at_zero"] == 0
    with Image.open(out / "audit.png") as image:
        image.verify()
    cli(*args, "--rim", source, status=2)
    cli("purify", "--input", source, "--output", result, "--seeds", "4.2;3", status=2)
    cli("purify", "--input", source, "--output", result, "--board", source, status=2)
    cli("purify", "--input", out / "absent.png", "--output", result, status=1)
    np.testing.assert_array_equal(np.array(Image.open(source)), scene())


def test_cli_benchmark(tmp_path):
    report = tmp_path / "results.json"
    data = cli("benchmark", "--report", report)
    assert data == json.loads(report.read_text())
    assert data["pair_count"] == len(data["pairs"]) == 36
    assert set(data["summary"]) == {"gaussian", "guided", "debanding", "smsp_full", "smsp"}
    for row in data["summary"].values():
        assert set(row) == {"flat_error_reduction", "complement_mae",
                            "edge_retention", "changed_outside_core"}
        assert all(np.isfinite(v) for v in row.values())


def test_cli_rejection_and_explicit_ablations(tmp_path):
    source, result, matte = (tmp_path / f"{s}.png" for s in ("source", "result", "matte"))
    rgb = scene()
    rgb[::2, :300] -= 32
    Image.fromarray(rgb).save(source)
    args = ("purify", "--input", source, "--output", result, "--matte", matte)
    assert cli(*args)["gate"] == "reject"
    np.testing.assert_array_equal(np.array(Image.open(result)), rgb)
    assert not np.array(Image.open(matte)).any()
    report = cli(*args, "--mode", "full", "--no-gate", "--no-chroma-guard",
                 "--no-gap-recall", "--hard-mask")
    assert report["gate"] == "bypass" and report["mode"] == "full"
    assert not report["gap_recall"] and not report["chroma_guard"]
    assert report["hard_mask"] and set(np.unique(np.array(Image.open(matte)))) == {0, 255}
    # The audit always retests the original gate, including after an override.
    assert audit_sky_files(source, result, matte)["gate"] == "reject"
