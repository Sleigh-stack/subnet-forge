from __future__ import annotations

import json

import pytest

from subnetforge.cli import EXIT_CONFLICT, EXIT_OK, EXIT_USAGE, main


def test_info(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["info", "10.0.0.0/24"]) == EXIT_OK
    output = capsys.readouterr().out

    assert "Network 10.0.0.0/24" in output
    assert "10.0.0.1 -> 10.0.0.254 (254)" in output


def test_info_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--json", "info", "10.0.0.0/24"]) == EXIT_OK
    payload = json.loads(capsys.readouterr().out)

    assert payload["cidr"] == "10.0.0.0/24"
    assert payload["hosts"] == 254


def test_split(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["split", "10.0.0.0/24", "--count", "4"]) == EXIT_OK
    output = capsys.readouterr().out

    assert "Split 10.0.0.0/24 into 4 subnets" in output
    assert "10.0.0.192/26" in output


def test_split_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--json", "split", "10.0.0.0/24", "--count", "2"]) == EXIT_OK
    payload = json.loads(capsys.readouterr().out)

    assert len(payload["subnets"]) == 2
    assert payload["subnets"][0]["cidr"] == "10.0.0.0/25"


def test_allocate(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["allocate", "10.0.0.0/24", "--request", "web:50", "--request", "db:10"])

    assert code == EXIT_OK
    output = capsys.readouterr().out
    assert "Plan for 10.0.0.0/24" in output
    assert "10.0.0.0/26" in output


def test_allocate_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--json", "allocate", "10.0.0.0/24", "--request", "web:50"])

    assert code == EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["allocations"][0]["label"] == "web"
    assert payload["utilisation"] == 0.25


def test_overlap_clean(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["overlap", "10.0.0.0/24", "10.0.1.0/24"]) == EXIT_OK
    assert "no overlaps" in capsys.readouterr().out


def test_overlap_conflict_exit_code(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["overlap", "10.0.0.0/24", "10.0.0.0/25"]) == EXIT_CONFLICT
    assert "1 conflict(s)" in capsys.readouterr().out


def test_overlap_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--json", "overlap", "10.0.0.0/16", "10.0.4.0/24"]) == EXIT_CONFLICT
    payload = json.loads(capsys.readouterr().out)

    assert payload["conflicts"] == [["10.0.0.0/16", "10.0.4.0/24"]]


def test_invalid_network_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["info", "10.0.0.5/24"]) == EXIT_USAGE
    assert "host bits set" in capsys.readouterr().err


def test_bad_request_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["allocate", "10.0.0.0/24", "--request", "web"]) == EXIT_USAGE
    assert "label:hosts" in capsys.readouterr().err
