"""Splitting and VLSM allocation.

Allocation uses the same approach a human would: sort the requests largest
first, then place each into the smallest free block that fits (best fit) and
carve the remainder into the blocks a router would accept as separate subnets.
Placing the big blocks first is what stops one oversized request from
fragmenting the space into unusable slivers.
"""

from __future__ import annotations

import ipaddress
import math
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from .cidr import AddressError, Network, parse

__all__ = [
    "Allocation",
    "Plan",
    "split",
    "prefix_for_hosts",
    "allocate",
    "parse_requests",
]


@dataclass(frozen=True)
class Allocation:
    label: str
    network: Network
    requested_hosts: int

    @property
    def waste(self) -> int:
        """Usable addresses allocated beyond what was requested."""
        return self.network.host_count - self.requested_hosts

    def row(self) -> dict:
        return {
            "label": self.label,
            "cidr": self.network.cidr,
            "requested": self.requested_hosts,
            "usable": self.network.host_count,
            "waste": self.waste,
            "first_host": self.network.first_host,
            "last_host": self.network.last_host,
        }


@dataclass
class Plan:
    parent: Network
    allocations: List[Allocation]

    @property
    def allocated_addresses(self) -> int:
        return sum(allocation.network.total_addresses for allocation in self.allocations)

    @property
    def free_addresses(self) -> int:
        return self.parent.total_addresses - self.allocated_addresses

    @property
    def utilisation(self) -> float:
        """Fraction of parent addresses committed, including network and broadcast."""
        if self.parent.total_addresses == 0:
            return 0.0
        return self.allocated_addresses / self.parent.total_addresses

    @property
    def host_utilisation(self) -> float:
        """Usable hosts requested as a fraction of usable host addresses."""
        if self.parent.host_count <= 0:
            return 0.0
        return sum(allocation.requested_hosts for allocation in self.allocations) / self.parent.host_count

    def rows(self) -> List[dict]:
        return [allocation.row() for allocation in sorted(self.allocations, key=lambda item: item.network.network)]


def split(parent: Network, count: int) -> List[Network]:
    """Split into ``count`` equal-size subnets, aligned, in address order.

    When ``count`` is not a power of two the smallest power-of-two subnet that
    yields at least ``count`` blocks is used, and exactly ``count`` are returned.
    The surviving remainder is reported by :func:`split_remainder`.
    """
    if count < 1:
        raise AddressError("count must be at least 1")
    if count == 1:
        return [parent]

    bits = math.ceil(math.log2(count))
    new_prefix = parent.prefix + bits
    if new_prefix > 32:
        raise AddressError(
            f"/{parent.prefix} cannot be split into {count} subnets: it would need a /{new_prefix}"
        )
    return [Network(subnet) for subnet in parent.network.subnets(new_prefix=new_prefix)][:count]


def prefix_for_hosts(hosts: int) -> int:
    """Smallest block that holds ``hosts`` addresses with room for network and broadcast.

    A single host gets a ``/32`` host route. Two or more hosts get at most a
    ``/30``: a ``/31`` is a legal two-address point-to-point link (RFC 3021), but
    handing one to a plan that asked for "two hosts" produces a block with no
    network or broadcast address, which is not what a subnet plan means.
    """
    if hosts < 1:
        raise AddressError("host count must be at least 1")
    if hosts > 2**32:
        raise AddressError(f"{hosts} hosts does not fit in IPv4")
    if hosts == 1:
        return 32
    for prefix in range(30, -1, -1):
        usable = 2 ** (32 - prefix) - 2
        if usable >= hosts:
            return prefix
    raise AddressError(f"no prefix can hold {hosts} hosts")  # pragma: no cover


def parse_requests(values: Sequence[str]) -> List[Tuple[str, int]]:
    """Parse ``label:hosts`` strings, rejecting malformed or duplicate labels."""
    requests: List[Tuple[str, int]] = []
    seen: Dict[str, int] = {}
    for value in values:
        if ":" not in value:
            raise AddressError(f"'{value}' is not label:hosts (for example web:250)")
        label, _, raw = value.partition(":")
        label = label.strip()
        if not label:
            raise AddressError(f"'{value}' has an empty label")
        if label in seen:
            raise AddressError(f"duplicate label '{label}'")
        try:
            hosts = int(raw)
        except ValueError:
            raise AddressError(f"'{value}' has a non-numeric host count") from None
        if hosts < 1:
            raise AddressError(f"'{label}' requests {hosts} hosts; at least 1 is required")
        seen[label] = hosts
        requests.append((label, hosts))
    return requests


def allocate(parent: Network, requests: Sequence[Tuple[str, int]]) -> Plan:
    """Allocate a block per request using best-fit, largest-first."""
    if not requests:
        raise AddressError("no allocation requests given")

    total_needed = 0
    sized: List[Tuple[str, int, int]] = []
    for label, hosts in requests:
        prefix = prefix_for_hosts(hosts)
        sized.append((label, hosts, prefix))
        total_needed += 2 ** (32 - prefix)

    if total_needed > parent.total_addresses:
        raise AddressError(
            f"{len(requests)} requests need {total_needed} addresses and {parent.cidr} "
            f"only has {parent.total_addresses}"
        )

    free: List[ipaddress.IPv4Network] = [parent.network]
    allocations: List[Allocation] = []

    # Largest blocks first (smallest prefix), then by label for a stable plan.
    for label, hosts, prefix in sorted(sized, key=lambda item: (item[2], item[0])):
        candidates = [block for block in free if block.prefixlen <= prefix]
        if not candidates:
            raise AddressError(
                f"no free block can hold '{label}' ({hosts} hosts, /{prefix}) inside {parent.cidr}"
            )
        # Best fit: the smallest adequate block (largest prefix), then the lowest address.
        block = min(candidates, key=lambda item: (-item.prefixlen, item.network_address))
        free.remove(block)

        pieces = list(block.subnets(new_prefix=prefix))
        allocations.append(Allocation(label=label, network=Network(pieces[0]), requested_hosts=hosts))
        free.extend(pieces[1:])

    return Plan(parent=parent, allocations=allocations)


def plan_from_strings(parent: str, requests: Sequence[str]) -> Plan:
    return allocate(parse(parent), parse_requests(requests))
