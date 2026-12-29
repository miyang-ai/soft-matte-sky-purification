"""Command line for the SMSP reference package."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from .audit import audit_sky_files, build_board
from .benchmark import run_benchmark
from .core import check_distinct_paths, purify_sky_file
from .ops import load_rgb


def _point(value):
    try:
        x, y = value.split(",")
        return int(x), int(y)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected a seed in x,y form") from exc


def _parser():
    parser = argparse.ArgumentParser(prog="smsp-purify", description="Soft-Matte Sky Purification")
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("purify", help="Blend an image's own fitted sky into a lossless PNG")
    audit = commands.add_parser("audit", help="Measure a saved result and its matte")
    bench = commands.add_parser("benchmark", help="Compare methods on procedural controlled pairs")
    for cmd in (run, audit, bench):
        cmd.add_argument("--report", type=Path, help="Also save stdout as JSON")
    for cmd in (run, audit):
        verb = "Write" if cmd is run else "Read"
        cmd.add_argument("--input", "--source", type=Path, required=True, help="Native RGB source")
        cmd.add_argument("--output", "--result", type=Path, required=True, help=f"{verb} result PNG")
        cmd.add_argument("--matte", type=Path, required=cmd is audit, help=f"{verb} final weight PNG")
        cmd.add_argument("--soft-matte", type=Path, help=f"{verb} pre-recall weight PNG")
        cmd.add_argument("--board", type=Path, help="Save an aligned diagnostic board PNG")
    run.add_argument("--mode", choices=("sky-only", "full"), default="sky-only",
                     help="Keep the source base (default) or process the whole frame")
    run.add_argument("--seeds", nargs="+", type=_point, default=[], metavar="X,Y",
                     help="Zero-based sky points, e.g. 48,60 70,52")
    run.add_argument("--support", type=Path, help="Save the gap candidate mask PNG")
    run.add_argument("--hard-mask", action="store_true", help="Threshold the main matte before recall")
    run.add_argument("--no-gap-recall", action="store_true", help="Omit the incremental blend")
    run.add_argument("--no-chroma-guard", action="store_true", help="Ablate connected-sky color protection")
    run.add_argument("--no-gate", action="store_true", help="Bypass residual rejection for an ablation")
    audit.add_argument("--gaps", type=Path, help="Fixed gap evaluation mask PNG")
    audit.add_argument("--rim", type=Path, help="Fixed canopy rim evaluation mask PNG")
    audit.add_argument("--edge-percent", type=int, choices=(10, 15), default=10,
                       help="Strongest gradients to compare, in percent")
    return parser


def _validate_paths(args):
    inputs, outputs = [], []
    for key, path in vars(args).items():
        if not isinstance(path, Path):
            continue
        if key in ("report", "board") or (args.action == "purify" and key != "input"):
            extension = ".json" if key == "report" else ".png"
            if path.suffix.lower() != extension:
                raise ValueError(f"Use {extension} for {key}")
            outputs.append(path.resolve())
        else:
            inputs.append(path.resolve())
    check_distinct_paths(*outputs)
    for source in inputs:
        check_distinct_paths(source, *outputs)


def _purify(args):
    result = purify_sky_file(
        args.input, args.output, matte=args.matte, mode=args.mode, seeds=args.seeds,
        hard_mask=args.hard_mask, gate=not args.no_gate, gap_recall=not args.no_gap_recall,
        chroma_guard=not args.no_chroma_guard,
    )
    for path, mask in ((args.support, result.recall_support), (args.soft_matte, result.soft_matte)):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(np.rint(mask * 255).astype(np.uint8)).save(path)
    if args.board:
        build_board(load_rgb(args.input), result.image, result.matte, args.board,
                    gaps=result.recall_support)
    return result.report


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        _validate_paths(args)
        if args.action == "purify":
            report = _purify(args)
        elif args.action == "audit":
            report = audit_sky_files(args.input, args.output, args.matte, rim=args.rim,
                                     gaps=args.gaps, soft_matte=args.soft_matte,
                                     board=args.board, edge_percent=args.edge_percent)
        else:
            report = run_benchmark()
        text = json.dumps(report, indent=2, allow_nan=False)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, Image.DecompressionBombError) as exc:
        print(f"{parser.prog}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
