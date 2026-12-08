"""subnet-forge — inspect, split and VLSM-allocate IPv4 space."""

from __future__ import annotations

from .cidr import AddressError, Network, find_overlaps, overlaps, parse
from .plan import Allocation, Plan, allocate, parse_requests, prefix_for_hosts, split

__version__ = "1.0.0"

__all__ = [
    "AddressError",
    "Allocation",
    "Network",
    "Plan",
    "allocate",
    "find_overlaps",
    "overlaps",
    "parse",
    "parse_requests",
    "prefix_for_hosts",
    "split",
    "__version__",
]
