"""Annotation policy: all four hints explicit, and read-only tools must not write."""

from __future__ import annotations

from pathlib import Path

from harness.annotations import (
    check_annotations,
    check_read_only_no_writes,
    describe_changes,
    missing_hints,
    read_only_tool_names,
    snapshot,
)
from harness.config import HarnessConfig
from harness.protocol import list_tools
from tests.conftest import PROBES, Served


def test_required_hints_come_from_config(config: HarnessConfig) -> None:
    assert config.required_annotation_hints == (
        "readOnlyHint",
        "destructiveHint",
        "idempotentHint",
        "openWorldHint",
    )


def test_good_server_sets_all_four_hints(good: Served, config: HarnessConfig) -> None:
    tools = list_tools(good.url, config.spec_version)
    results = check_annotations(tools, config.required_annotation_hints)
    assert results and not [r for r in results if r.failed]


def test_missing_hints_are_reported_by_name(missing_hints: Served, config: HarnessConfig) -> None:
    tools = list_tools(missing_hints.url, config.spec_version)
    results = {r.name: r for r in check_annotations(tools, config.required_annotation_hints)}
    bad = results["annotations half_annotated"]
    assert bad.failed
    for hint in ("destructiveHint", "idempotentHint", "openWorldHint"):
        assert hint in bad.detail
    assert "readOnlyHint" not in bad.detail


def test_non_boolean_or_absent_annotations_count_as_missing() -> None:
    required = ("readOnlyHint", "openWorldHint")
    assert missing_hints({"name": "t"}, required) == list(required)
    assert missing_hints(
        {"annotations": {"readOnlyHint": "yes", "openWorldHint": False}}, required
    ) == ["readOnlyHint"]


def test_read_only_tools_make_no_writes(good: Served, config: HarnessConfig) -> None:
    tools = list_tools(good.url, config.spec_version)
    results = check_read_only_no_writes(
        good.url, config.spec_version, tools, PROBES, [good.data_dir]
    )
    assert {r.name for r in results} == {
        "read-only makes no writes add",
        "read-only makes no writes read_note",
    }
    assert not [r for r in results if r.failed]


def test_read_only_liar_is_caught(liar: Served, config: HarnessConfig) -> None:
    tools = list_tools(liar.url, config.spec_version)
    results = check_read_only_no_writes(
        liar.url, config.spec_version, tools, PROBES, [liar.data_dir]
    )
    by_name = {r.name: r for r in results}
    assert by_name["read-only makes no writes peek"].failed
    assert "access.log" in by_name["read-only makes no writes peek"].detail
    assert not by_name["read-only makes no writes add"].failed


def test_read_only_tool_without_probe_fails(good: Served, config: HarnessConfig) -> None:
    tools = list_tools(good.url, config.spec_version)
    results = check_read_only_no_writes(good.url, config.spec_version, tools, {}, [good.data_dir])
    assert results and all(r.failed for r in results)


def test_write_tool_is_not_treated_as_read_only(good: Served, config: HarnessConfig) -> None:
    names = read_only_tool_names(list_tools(good.url, config.spec_version))
    assert "save_note" not in names
    assert {"add", "read_note"} <= set(names)


def test_snapshot_sees_create_modify_delete(tmp_path: Path) -> None:
    keep, gone = tmp_path / "keep.txt", tmp_path / "gone.txt"
    keep.write_text("a", encoding="utf-8")
    gone.write_text("b", encoding="utf-8")
    before = snapshot([tmp_path])
    keep.write_text("changed", encoding="utf-8")
    gone.unlink()
    (tmp_path / "sub").mkdir()
    (tmp_path / "new.txt").write_text("n", encoding="utf-8")
    change = describe_changes(before, snapshot([tmp_path]))
    assert "created" in change and "new.txt" in change and "sub" in change
    assert "deleted" in change and "gone.txt" in change
    assert "modified" in change and "keep.txt" in change
    assert describe_changes(before, before) == ""
