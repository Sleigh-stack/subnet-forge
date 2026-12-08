from __future__ import annotations

import pytest

from subnetforge.cidr import AddressError, parse
from subnetforge.plan import allocate, parse_requests, split


def test_split_into_power_of_two() -> None:
    subnets = split(parse("10.0.0.0/24"), 4)

    assert [subnet.cidr for subnet in subnets] == [
        "10.0.0.0/26",
        "10.0.0.64/26",
        "10.0.0.128/26",
        "10.0.0.192/26",
    ]
    assert all(subnet.host_count == 62 for subnet in subnets)


def test_split_into_non_power_of_two_returns_exact_count() -> None:
    subnets = split(parse("10.0.0.0/24"), 3)

    assert len(subnets) == 3
    assert {subnet.prefix for subnet in subnets} == {26}
    assert subnets[0].cidr == "10.0.0.0/26"


def test_split_of_one_returns_the_parent() -> None:
    parent = parse("10.0.0.0/24")

    assert split(parent, 1) == [parent]


def test_split_rejects_impossible_counts() -> None:
    with pytest.raises(AddressError, match="cannot be split"):
        split(parse("10.0.0.0/30"), 8)
    with pytest.raises(AddressError, match="at least 1"):
        split(parse("10.0.0.0/24"), 0)


def test_parse_requests() -> None:
    assert parse_requests(["web:250", "db:40"]) == [("web", 250), ("db", 40)]


@pytest.mark.parametrize("value", ["web", ":10", "web:many", "web:0", "web:-5"])
def test_parse_requests_rejects_bad_values(value: str) -> None:
    with pytest.raises(AddressError):
        parse_requests([value])


def test_parse_requests_rejects_duplicate_labels() -> None:
    with pytest.raises(AddressError, match="duplicate label 'web'"):
        parse_requests(["web:10", "web:20"])


def test_allocate_fits_requests_without_overlap() -> None:
    plan = allocate(parse("10.0.0.0/24"), [("web", 50), ("db", 10), ("mgmt", 6)])

    # Best fit: 50 hosts -> /26, 10 hosts -> /28, 6 hosts -> /29 (exactly 6 usable).
    cidrs = {allocation.label: allocation.network.cidr for allocation in plan.allocations}
    assert cidrs == {"web": "10.0.0.0/26", "db": "10.0.0.64/28", "mgmt": "10.0.0.80/29"}

    networks = [allocation.network.network for allocation in plan.allocations]
    for index, left in enumerate(networks):
        for right in networks[index + 1:]:
            assert not left.overlaps(right)


def test_allocate_is_aligned_to_the_parent() -> None:
    parent = parse("172.16.0.0/16")
    plan = allocate(parent, [("a", 1000), ("b", 500), ("c", 2)])

    for allocation in plan.allocations:
        assert allocation.network.network.subnet_of(parent.network)


def test_allocate_places_largest_first() -> None:
    plan = allocate(parse("10.0.0.0/24"), [("small", 2), ("large", 100)])

    by_label = {allocation.label: allocation.network.cidr for allocation in plan.allocations}
    assert by_label["large"] == "10.0.0.0/25"
    assert by_label["small"] == "10.0.0.128/30"


def test_allocate_reports_waste() -> None:
    plan = allocate(parse("10.0.0.0/24"), [("tiny", 1)])

    assert plan.allocations[0].network.cidr == "10.0.0.0/32"
    assert plan.allocations[0].waste == 0
    assert plan.free_addresses == 255


def test_allocate_utilisation() -> None:
    plan = allocate(parse("10.0.0.0/24"), [("half", 126)])

    assert plan.utilisation == pytest.approx(128 / 256)
    assert plan.host_utilisation == pytest.approx(126 / 254)


def test_allocate_rejects_oversubscription() -> None:
    with pytest.raises(AddressError, match="only has 256"):
        allocate(parse("10.0.0.0/24"), [("a", 200), ("b", 200)])


def test_allocate_can_fill_the_parent_exactly() -> None:
    # 128 + 64 + 32 + 16 + 16 addresses = the whole /24.
    plan = allocate(
        parse("10.0.0.0/24"),
        [("a", 126), ("b", 62), ("c", 30), ("d", 14), ("e", 14)],
    )

    assert plan.free_addresses == 0
    assert plan.utilisation == 1.0
    assert sorted((allocation.network.cidr for allocation in plan.allocations)) == [
        "10.0.0.0/25",
        "10.0.0.128/26",
        "10.0.0.192/27",
        "10.0.0.224/28",
        "10.0.0.240/28",
    ]


def test_allocate_rejects_duplicate_labels() -> None:
    with pytest.raises(AddressError, match="duplicate label"):
        allocate(parse("10.0.0.0/24"), parse_requests(["a:10", "a:20"]))


def test_allocate_requires_requests() -> None:
    with pytest.raises(AddressError, match="no allocation requests"):
        allocate(parse("10.0.0.0/24"), [])


def test_rows_are_sorted_by_address() -> None:
    plan = allocate(parse("10.0.0.0/24"), [("b", 10), ("a", 60)])

    addresses = [row["cidr"] for row in plan.rows()]
    assert addresses == sorted(addresses, key=lambda cidr: int(cidr.split("/")[0].split(".")[-1]))
