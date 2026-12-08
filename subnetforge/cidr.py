"""IPv4 network arithmetic with the edge cases spelled out.

Python's :mod:`ipaddress` is correct but does not answer the questions a network
plan actually asks: how many *usable* hosts, what does this subnet look like as
a row in a plan, and where does an allocation fit. Those live here.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

__all__ = ["Network", "parse", "host_count", "overlaps", "find_overlaps", "AddressError"]


class AddressError(ValueError):
    """Raised with a message naming the offending value."""


@dataclass(frozen=True)
class Network:
    """A subnet plus the derived values a plan needs."""

    network: ipaddress.IPv4Network

    @property
    def prefix(self) -> int:
        return self.network.prefixlen

    @property
    def cidr(self) -> str:
        return str(self.network)

    @property
    def netmask(self) -> str:
        return str(self.network.netmask)

    @property
    def wildcard(self) -> str:
        return str(self.network.hostmask)

    @property
    def broadcast(self) -> str:
        return str(self.network.broadcast_address)

    @property
    def first_host(self) -> str:
        # A /31 has no network or broadcast address: both addresses are hosts.
        if self.prefix >= 31:
            return str(self.network.network_address)
        return str(self.network.network_address + 1)

    @property
    def last_host(self) -> str:
        if self.prefix >= 31:
            return str(self.network.broadcast_address)
        return str(self.network.broadcast_address - 1)

    @property
    def total_addresses(self) -> int:
        return int(self.network.num_addresses)

    @property
    def host_count(self) -> int:
        """Usable host addresses.

        ``/31`` is a point-to-point link with two usable addresses (RFC 3021) and
        ``/32`` is a single host; subtracting two from either would report a
        negative or zero capacity that network engineers know to be wrong.
        """
        if self.prefix == 32:
            return 1
        if self.prefix == 31:
            return 2
        return self.total_addresses - 2

    def contains(self, other: "Network") -> bool:
        return other.network.subnet_of(self.network)

    def row(self) -> dict:
        return {
            "cidr": self.cidr,
            "netmask": self.netmask,
            "wildcard": self.wildcard,
            "first_host": self.first_host,
            "last_host": self.last_host,
            "broadcast": self.broadcast,
            "hosts": self.host_count,
            "addresses": self.total_addresses,
        }


def parse(value: str) -> Network:
    """Parse ``10.0.0.0/24`` into a :class:`Network`.

    Host bits are rejected rather than silently masked, because ``10.0.0.5/24``
    in a plan almost always means the author expected a host, not a network.
    """
    if not isinstance(value, str) or "/" not in value.strip():
        raise AddressError(f"'{value}' is not CIDR notation (expected address/prefix)")
    try:
        network = ipaddress.IPv4Network(value.strip(), strict=True)
    except ValueError as error:
        text = str(error)
        if "has host bits set" in text:
            raise AddressError(
                f"'{value}' has host bits set; use the network address or expect_hosts"
            ) from error
        raise AddressError(f"'{value}' is not a valid IPv4 network: {text}") from error
    return Network(network)


def parse_address(value: str) -> ipaddress.IPv4Address:
    try:
        return ipaddress.IPv4Address(value.strip())
    except ValueError as error:
        raise AddressError(f"'{value}' is not a valid IPv4 address") from error


def host_count(value: str) -> int:
    return parse(value).host_count


def overlaps(left: Network, right: Network) -> bool:
    """True when the two ranges share any address."""
    return left.network.overlaps(right.network)


def find_overlaps(networks: Sequence[Network]) -> List[tuple]:
    """Every conflicting pair, as ``(left, right)``. Empty when the plan is clean."""
    conflicts = []
    for index, left in enumerate(networks):
        for right in networks[index + 1:]:
            if overlaps(left, right):
                conflicts.append((left, right))
    return conflicts


def from_networks(networks: Iterable[ipaddress.IPv4Network]) -> List[Network]:
    return [Network(network) for network in networks]
