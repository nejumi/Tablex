from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from tabular_harness.services.solution_library import (
    DESTINATION,
    compile_library,
    workspace_solution_library,
)


def test_deliver_only_approved_solution_metadata(tmp_path: Path, monkeypatch: Any) -> None:
    def row(slug: str, url: str) -> dict[str, Any]:
        return dict(slug=slug, title=slug, url=url, year="2023", kind="code", metric="mae", rank="2")

    rows = [
        row("allowed", "https://example.com/c/first"),
        row("hidden", "https://example.com/c/second"),
        row("allowed", "https://www.example.com/competitions/second/?view=code"),
        row("unrelated", "https://example.com/c/third"),
    ]
    index = {"links": rows, "source": "local", "git_blob": "test"}
    with pytest.raises(ValueError, match="Unknown competition"):
        compile_library(index, "MIT", allow=set(), exclude={"typo"})
    data = compile_library(index, "MIT", allow={"allowed"}, exclude={"hidden"})
    assert b"second" not in data and b"third" not in data and b"hidden" not in data
    path = tmp_path / "pack.jsonl"
    workspace = tmp_path / "session"
    path.write_bytes(data)
    monkeypatch.setenv("TABLEX_SOLUTION_LIBRARY", str(path))
    status = workspace_solution_library(workspace)
    assert status["entries"] == 1
    dest = workspace / DESTINATION
    assert json.loads(dest.read_bytes().splitlines()[1])["slug"] == "allowed"
    path.write_text("malformed")
    assert workspace_solution_library(workspace)["status"] == "unavailable"
    assert not dest.exists()
    path.write_bytes(data)
    workspace_solution_library(workspace)
    monkeypatch.delenv("TABLEX_SOLUTION_LIBRARY")
    assert workspace_solution_library(workspace)["status"] == "disabled"
    assert not dest.exists()
