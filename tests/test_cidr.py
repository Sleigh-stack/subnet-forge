from __future__ import annotations

import pytest

from subnetforge.cidr import AddressError, Network, find_overlaps, overlaps, parse
from subnetforge.plan import prefix_for_hosts


def test_parse_reports_derived_values() -> None:
    network = parse("10.0.0.0/24")

    assert network.cidr == "10.0.0.0/24"
    assert network.prefix == 24
    assert network.netmask == "255.255.255.0"
    assert network.wildcard == "0.0.0.255"
    assert network.broadcast == "10.0.0.255"
    assert (network.first_host, network.last_host) == ("10.0.0.1", "10.0.0.254")
    assert network.host_count == 254
    assert network.total_addresses == 256


@pytest.mark.parametrize(
    ("cidr", "hosts"),
    [
        ("10.0.0.0/24", 254),
        ("10.0.0.0/29", 6),
        ("10.0.0.0/30", 2),
        ("10.0.0.0/31", 2),
        ("10.0.0.1/32", 1),
    ],
)
def test_usable_host_counts_include_point_to_point_links(cidr: str, hosts: int) -> None:
    assert parse(cidr).host_count == hosts


def test_point_to_point_range_is_the_two_addresses() -> None:
    network = parse("10.0.0.0/31")

    assert (network.first_host, network.last_host) == ("10.0.0.0", "10.0.0.1")


def test_host_bits_are_rejected() -> None:
    with pytest.raises(AddressError, match="host bits set"):
        parse("10.0.0.5/24")


def test_missing_prefix_is_rejected() -> None:
    with pytest.raises(AddressError, match="not CIDR notation"):
        parse("10.0.0.1")


def test_invalid_octet_is_rejected() -> None:
    with pytest.raises(AddressError, match="not a valid IPv4 network"):
        parse("10.0.0.256/24")


def test_ipv6_is_rejected() -> None:
    with pytest.raises(AddressError):
        parse("2001:db8::/32")


def test_row_matches_the_properties() -> None:
    row = parse("192.168.10.0/23").row()

    assert row == {
        "cidr": "192.168.10.0/23",
        "netmask": "255.255.254.0",
        "wildcard": "0.0.1.255",
        "first_host": "192.168.10.1",
        "last_host": "192.168.11.254",
        "broadcast": "192.168.11.255",
        "hosts": 510,
        "addresses": 512,
    }


def test_overlap_detection_covers_nesting_and_identity() -> None:
    assert overlaps(parse("10.0.0.0/16"), parse("10.0.5.0/24"))
    assert overlaps(parse("10.0.0.0/24"), parse("10.0.0.0/24"))
    assert not overlaps(parse("10.0.0.0/24"), parse("10.0.1.0/24"))


def test_find_overlaps_lists_every_conflict_once() -> None:
    networks = [parse("10.0.0.0/24"), parse("10.0.0.0/25"), parse("10.0.1.0/24")]

    pairs = [(left.cidr, right.cidr) for left, right in find_overlaps(networks)]

    assert pairs == [("10.0.0.0/24", "10.0.0.0/25")]


@pytest.mark.parametrize(
    ("hosts", "prefix"),
    [(1, 32), (2, 30), (6, 29), (14, 28), (100, 25), (254, 24), (1000, 22), (65534, 16)],
)
def test_prefix_for_hosts(hosts: int, prefix: int) -> None:
    assert prefix_for_hosts(hosts) == prefix


def test_prefix_for_hosts_accepts_the_boundary_case() -> None:
    assert Network.__module__  # imported for type completeness
    assert prefix_for_hosts(255) == 23
    assert prefix_for_hosts(256) == 23


def test_prefix_for_hosts_rejects_zero() -> None:
    with pytest.raises(AddressError, match="at least 1"):
        prefix_for_hosts(0)
