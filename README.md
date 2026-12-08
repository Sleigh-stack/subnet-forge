<div align="center">
  <img src="assets/banner.svg" alt="subnet-forge" width="100%">
</div>

<div align="center">

[![CI](https://github.com/Sleigh-stack/subnet-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/Sleigh-stack/subnet-forge/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-56%20passing-2dd4bf)](tests)
[![Python](https://img.shields.io/badge/python-3.10%2B-4f8ef7)](https://www.python.org)
[![Dependencies](https://img.shields.io/badge/runtime%20deps-none-34d399)](#design-notes)
[![License](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)

</div>

## What this is

Address planning is the part of network work that is still done in a spreadsheet: split the `/22`, remember which
`/26` went where, and hope nobody reuses one.

`subnet-forge` does it from the command line, with the arithmetic shown rather than implied.

```console
$ subnet-forge allocate 10.20.0.0/22 --request web:400 --request api:180 --request db:40 --request mgmt:12

Plan for 10.20.0.0/22

  requests       4
  allocated      848 addresses (82.8% of the parent)
  free           176 addresses
  host use       61.8% of usable capacity

label  cidr           wanted  usable  waste  range
-----  -------------  ------  ------  -----  -----------------------
web    10.20.0.0/23   400     510     110    10.20.0.1 -> 10.20.1.254
api    10.20.2.0/24   180     254     74     10.20.2.1 -> 10.20.2.254
db     10.20.3.0/26   40      62      22     10.20.3.1 -> 10.20.3.62
mgmt   10.20.3.64/28  12      14      2      10.20.3.65 -> 10.20.3.78
```

## Commands

| Command | What it does |
|---|---|
| `subnet-forge info 10.0.0.0/24` | Netmask, wildcard, usable range, host count |
| `subnet-forge split 10.0.0.0/24 --count 6` | Equal-size aligned subnets |
| `subnet-forge allocate 10.0.0.0/22 --request web:400 ...` | VLSM allocation, largest first, best fit |
| `subnet-forge overlap 10.0.0.0/24 10.0.1.0/25` | Conflict detection, exit `3` on overlap |

Every command takes `--json` for scripting.

## The arithmetic that is easy to get wrong

These are the cases the tests pin down, because they are the ones a spreadsheet gets silently wrong:

| Case | Behaviour | Why |
|---|---|---|
| `/31` | 2 usable hosts, range is both addresses | RFC 3021 point-to-point links have no network or broadcast address |
| `/32` | 1 usable host | A host route |
| A 2-host request | Allocated as `/30`, not `/31` | A plan's block is expected to hold hosts with network and broadcast addresses; a `/31` breaks that convention, so it is only produced if you ask for it explicitly |
| Non-power-of-two split | `--count 3` on a `/24` returns three `/26`s | Alignment beats packing: every block is a legal subnet of the parent |
| Host bits in input | `10.0.0.5/24` is rejected | In a plan that almost always means the author expected a host, so guessing is worse than failing |
| Oversubscription | Rejected before allocating anything, with both totals | Half-applied plans are how addresses get double-booked |

## Allocation algorithm

```
sort requests by required prefix, largest block first   ← stops a small request fragmenting the space
for each request:
    pick the smallest free block that fits (best fit, lowest address on ties)
    allocate the first aligned subnet of that size inside it
    return the remainder to the free list
```

Largest-first with best-fit is what makes the packing efficient; allocating a `/28` before a `/25` is exactly how a
`/24` ends up with unusable holes. There is a test that fills a `/24` completely to prove the arithmetic closes.

## Usage

```bash
pip install git+https://github.com/Sleigh-stack/subnet-forge.git

subnet-forge info 192.168.10.0/23
subnet-forge split 10.0.0.0/16 --count 8 --json
subnet-forge allocate 10.0.0.0/24 --request web:50 --request db:10 --request mgmt:6
subnet-forge overlap 10.0.0.0/24 10.0.1.0/24 10.0.0.128/25
```

Exit codes: `0` ok, `2` invalid input, `3` overlaps found. Nothing crashes on bad input; the error names the value.

## Architecture

```mermaid
flowchart LR
  A["CIDR string"] --> B["cidr.py<br/>parse · host maths · overlap"]
  B --> C["plan.py<br/>split · VLSM allocate"]
  C --> D["report.py<br/>aligned tables"]
  D --> E["cli.py<br/>--json · exit codes"]
```

`cidr.py` owns every fact about one network; `plan.py` owns placement and never formats; `report.py` never computes.

## Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

```
56 passed in 0.05s
```

Includes the `/30`–`/32` boundaries, non-power-of-two splits, an exactly-full allocation, oversubscription, nested
overlap detection, and every CLI exit code.

## Design notes

- **Standard library only.** `ipaddress` does the bit arithmetic; this tool adds the planning layer above it.
- **Reject, do not repair.** Host bits, reversed ranges and impossible counts are errors, not warnings.
- **Waste is a column, not a footnote.** Seeing `waste 110` on a `/23` is how you learn to size requests properly.
- **IPv4 only.** IPv6 planning is a different problem (no broadcast, no NAT, no scarcity); faking it here would be
  worse than not offering it.

## Licence

MIT — see [LICENSE](LICENSE).
