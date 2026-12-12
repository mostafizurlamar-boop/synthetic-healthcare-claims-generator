"""Command-line interface: ``synclaims <command>``."""

from __future__ import annotations

import argparse
import sys

import synclaims
from synclaims.reporting import file_sha256


def _cmd_make_claims(args: argparse.Namespace) -> int:
    from synclaims import write_claims

    paths = write_claims(args.out, seed=args.seed, n_claims=args.claims)
    for path in paths.values():
        print(f"wrote {path.as_posix()}")
    return 0


def _cmd_check_claims(args: argparse.Namespace) -> int:
    from pathlib import Path

    import pandas as pd

    from synclaims import load_claims, run_checks, scorecard
    from synclaims.report import write_outputs

    claims = load_claims(args.claims)
    notes = []
    procedures = None
    command = f"synclaims check --claims {Path(args.claims).as_posix()} --out {Path(args.out).as_posix()}"
    if args.procedures:
        procedures = pd.read_csv(args.procedures, dtype={"procedure_code": str})
        for name in ("procedure_code", "fee", "max_units_per_day"):
            if name not in procedures.columns:
                raise ValueError(f"{args.procedures}: column '{name}' not found.")
        command += f" --procedures {Path(args.procedures).as_posix()}"
    else:
        notes.append("The units and charge checks were skipped: no procedure reference table was given.")
    flags = run_checks(claims, procedures, max_claims_per_provider_day=args.max_claims_per_provider_day)
    card = None
    if args.key:
        key = pd.read_csv(args.key, dtype={"claim_id": str})
        if "scenario" not in key.columns or "claim_id" not in key.columns:
            raise ValueError(f"{args.key}: expected columns 'claim_id' and 'scenario'.")
        card = scorecard(flags, key, len(claims))
        command += f" --key {Path(args.key).as_posix()}"
    command += f" --max-claims-per-provider-day {args.max_claims_per_provider_day}"
    paths = write_outputs(claims, flags, card, notes, args.out, args.claims, file_sha256(args.claims), command)
    print(f"wrote {paths['report'].as_posix()} ({flags['claim_id'].nunique()} claims flagged)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="synclaims",
        description="Synthetic Healthcare Claims Test Generator. Every record it writes is fictional.",
    )
    parser.add_argument("--version", action="version", version=f"synclaims {synclaims.__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    make_claims = commands.add_parser("make", help="write synthetic healthcare claims with test scenarios")
    make_claims.add_argument("--out", required=True, help="directory to write the CSV files to")
    make_claims.add_argument("--seed", type=int, default=11)
    make_claims.add_argument("--claims", type=int, default=12_000, help="number of ordinary claims to generate")
    make_claims.set_defaults(func=_cmd_make_claims)

    check_claims = commands.add_parser(
        "check", help="run explained checks on a claims file and score them against an answer key"
    )
    check_claims.add_argument("--claims", required=True, help="claims CSV file")
    check_claims.add_argument("--out", required=True, help="directory to write the results to")
    check_claims.add_argument("--procedures", help="procedure reference CSV with fee and max_units_per_day")
    check_claims.add_argument("--key", help="synthetic answer key with claim_id and scenario")
    check_claims.add_argument("--max-claims-per-provider-day", type=int, default=40)
    check_claims.set_defaults(func=_cmd_check_claims)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
