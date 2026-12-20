"""The command line, the server launcher and config loading."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from harness.__main__ import main
from harness.config import load_config
from harness.results import CheckResult, format_results
from harness.server_proc import running_server
from tests.conftest import FIXTURE, PROBES, Served


@pytest.fixture
def probes_file(tmp_path: Path) -> Path:
    path = tmp_path / "probes.json"
    path.write_text(json.dumps(PROBES), encoding="utf-8")
    return path


def test_all_checks_pass_on_good_server(
    good: Served, probes_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        ["all", "--url", good.url, "--probes", str(probes_file), "--watch", str(good.data_dir)]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    assert "PASS  server/discover" in out and "0 failed" in out
    assert "official server-stateless" in out


def test_annotations_command_fails_on_missing_hints(
    missing_hints: Served, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["annotations", "--url", missing_hints.url]) == 1
    assert "FAIL  annotations half_annotated" in capsys.readouterr().out


def test_readonly_command_catches_the_liar(
    liar: Served, probes_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [
        "readonly",
        "--url",
        liar.url,
        "--probes",
        str(probes_file),
        "--watch",
        str(liar.data_dir),
    ]
    assert main(args) == 1
    assert "FAIL  read-only makes no writes peek" in capsys.readouterr().out


def test_readonly_requires_watch_directories(
    good: Served, probes_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["readonly", "--url", good.url, "--probes", str(probes_file)]) == 1
    assert "--watch" in capsys.readouterr().out


def test_start_command_launches_and_stops_the_server(
    tmp_path: Path, probes_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "d"
    data_dir.mkdir()
    (data_dir / "hello.txt").write_text("hi", encoding="utf-8")
    start = f"{sys.executable} {FIXTURE} --port {{port}} --data-dir {data_dir}"
    assert main(["protocol", "--start", start, "--probes", str(probes_file)]) == 0
    assert "0 failed" in capsys.readouterr().out


def test_node_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["node"]) == 0
    assert "PASS  node requirement" in capsys.readouterr().out


def test_missing_target_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["protocol"]) == 2
    assert "--url or --start" in capsys.readouterr().err


def test_server_that_exits_early_reports_its_stderr() -> None:
    command = f"{sys.executable} -c \"import sys; sys.stderr.write('boom'); sys.exit(3)\""
    with (
        pytest.raises(RuntimeError, match="exited early with code 3") as caught,
        running_server(command, "2026-07-28"),
    ):
        pass
    assert "boom" in str(caught.value)


def test_server_that_never_answers_times_out() -> None:
    command = f'{sys.executable} -c "import time; time.sleep(60)"'
    with (
        pytest.raises(RuntimeError, match="did not answer"),
        running_server(command, "2026-07-28", timeout_s=1.0),
    ):
        pass


def test_config_loads_and_coverage_number_is_set_once() -> None:
    config = load_config()
    assert config.spec_version == "2026-07-28"
    assert config.conformance_baseline.exists()
    pyproject = (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert [ln for ln in pyproject.splitlines() if ln.startswith("fail_under")] == [
        "fail_under = 80"
    ]


def test_format_results_counts_failures() -> None:
    text = format_results([CheckResult("a", "pass"), CheckResult("b", "fail", "why")])
    assert "FAIL  b: why" in text and text.endswith("1 ok, 1 failed")
