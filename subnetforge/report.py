"""Text tables for the terminal.

Small on purpose: a network plan is read in a terminal next to the commands that
produced it, so there is no styling beyond aligned columns.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from .cidr import Network
from .plan import Plan

__all__ = ["table", "render_info", "render_split", "render_plan"]


def table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    materialised = [[str(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    aligned = ["left"] * len(headers)
    for row in materialised:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def pad(cell: str, index: int) -> str:
        return cell.rjust(widths[index]) if aligned[index] == "right" else cell.ljust(widths[index])

    lines = ["  ".join(pad(header, index) for index, header in enumerate(headers))]
    lines.append("  ".join("-" * width for width in widths))
    lines += ["  ".join(pad(cell, index) for index, cell in enumerate(row)) for row in materialised]
    return "\n".join(lines)


def render_info(network: Network) -> str:
    return "\n".join(
        [
            f"Network {network.cidr}",
            "",
            f"  netmask        {network.netmask}",
            f"  wildcard       {network.wildcard}",
            f"  address range  {network.network.network_address} -> {network.broadcast}",
            f"  usable hosts   {network.first_host} -> {network.last_host} ({network.host_count})",
            f"  total          {network.total_addresses} addresses",
        ]
    )


def render_split(parent: Network, subnets: Sequence[Network]) -> str:
    rows = [(index + 1, subnet.cidr, subnet.first_host, subnet.last_host, subnet.host_count)
            for index, subnet in enumerate(subnets)]
    body = table(["#", "cidr", "first host", "last host", "hosts"], rows)
    return f"Split {parent.cidr} into {len(subnets)} subnets\n\n{body}"


def render_plan(plan: Plan) -> str:
    rows = [
        (allocation.label, allocation.network.cidr, allocation.requested_hosts,
         allocation.network.host_count, allocation.waste,
         f"{allocation.network.first_host} -> {allocation.network.last_host}")
        for allocation in sorted(plan.allocations, key=lambda item: item.network.network)
    ]
    body = table(["label", "cidr", "wanted", "usable", "waste", "range"], rows)
    summary = "\n".join(
        [
            f"Plan for {plan.parent.cidr}",
            "",
            f"  requests       {len(plan.allocations)}",
            f"  allocated      {plan.allocated_addresses} addresses "
            f"({plan.utilisation:.1%} of the parent)",
            f"  free           {plan.free_addresses} addresses",
            f"  host use       {plan.host_utilisation:.1%} of usable capacity",
        ]
    )
    return f"{summary}\n\n{body}"
