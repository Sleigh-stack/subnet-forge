"""Command line entry point for subnet-forge."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from .cidr import AddressError, Network, find_overlaps, parse
from .plan import allocate, parse_requests, split
from .report import render_info, render_plan, render_split

__all__ = ["build_parser", "main"]

EXIT_OK = 0
EXIT_CONFLICT = 3
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subnet-forge",
        description="Inspect, split and VLSM-allocate IPv4 space without a spreadsheet.",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    subparsers = parser.add_subparsers(dest="command", required=True)

    info = subparsers.add_parser("info", help="describe one network")
    info.add_argument("cidr")

    splitting = subparsers.add_parser("split", help="split a network into equal subnets")
    splitting.add_argument("cidr")
    splitting.add_argument("--count", type=int, required=True, help="number of subnets")

    allocation = subparsers.add_parser("allocate", help="VLSM allocation from label:hosts requests")
    allocation.add_argument("cidr")
    allocation.add_argument(
        "--request",
        action="append",
        default=[],
        metavar="LABEL:HOSTS",
        help="repeatable, e.g. --request web:250 --request db:40",
    )

    overlap = subparsers.add_parser("overlap", help="check a list of networks for conflicts")
    overlap.add_argument("cidrs", nargs="+")

    return parser


def _safe_stdout() -> None:
    """Use UTF-8 where possible; legacy Windows consoles default to cp1252."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):  # pragma: no cover
        pass


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    _safe_stdout()

    try:
        if args.command == "info":
            network = parse(args.cidr)
            if args.json:
                print(json.dumps(network.row(), indent=2))
            else:
                print(render_info(network))
            return EXIT_OK

        if args.command == "split":
            parent = parse(args.cidr)
            subnets = split(parent, args.count)
            if args.json:
                print(json.dumps({"parent": parent.cidr, "subnets": [subnet.row() for subnet in subnets]}, indent=2))
            else:
                print(render_split(parent, subnets))
            return EXIT_OK

        if args.command == "allocate":
            parent = parse(args.cidr)
            plan = allocate(parent, parse_requests(args.request))
            if args.json:
                print(
                    json.dumps(
                        {
                            "parent": plan.parent.cidr,
                            "utilisation": round(plan.utilisation, 4),
                            "host_utilisation": round(plan.host_utilisation, 4),
                            "free_addresses": plan.free_addresses,
                            "allocations": plan.rows(),
                        },
                        indent=2,
                    )
                )
            else:
                print(render_plan(plan))
            return EXIT_OK

        if args.command == "overlap":
            networks = [parse(value) for value in args.cidrs]
            conflicts = find_overlaps(networks)
            if args.json:
                print(
                    json.dumps(
                        {
                            "networks": [network.cidr for network in networks],
                            "conflicts": [[left.cidr, right.cidr] for left, right in conflicts],
                        },
                        indent=2,
                    )
                )
            elif conflicts:
                print(f"{len(conflicts)} conflict(s):")
                for left, right in conflicts:
                    print(f"  {left.cidr} overlaps {right.cidr}")
            else:
                print(f"{len(networks)} networks, no overlaps.")
            return EXIT_CONFLICT if conflicts else EXIT_OK

    except AddressError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE

    return EXIT_USAGE  # pragma: no cover - argparse guarantees a command


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
