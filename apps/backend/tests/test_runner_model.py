from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from tabular_harness.services import runner_model
from tabular_harness.services.runner_model import RunnerModel, catalog_default, resolve_runner_model


def test_catalog_checks_all_pages_and_ignores_hidden_models() -> None:
    def get_page(cursor: str | None) -> dict[str, Any]:
        if cursor is None:
            return {"data": [
                {"model": "z-last", "isDefault": False},
                {"model": "hidden", "hidden": True, "isDefault": True},
            ], "nextCursor": "more"}
        assert cursor == "more"
        return {"data": [{"model": "recommended", "hidden": False, "isDefault": True}]}

    assert catalog_default(get_page) == "recommended"
    assert catalog_default(lambda _: {"data": [], "nextCursor": "repeat"}) is None
    assert catalog_default(lambda _: {"data": [
        {"model": "x", "isDefault": True}, {"model": "y", "isDefault": True},
    ]}) is None


def test_recheck_default_on_resume_and_never_replace_a_pin(monkeypatch: pytest.MonkeyPatch) -> None:
    versions = iter(["first", "second", None])
    monkeypatch.setattr(runner_model, "read_catalog_default", lambda *_: next(versions))
    assert resolve_runner_model("codex-default", {}) == RunnerModel("first", "provider_default")
    assert resolve_runner_model("fixed", {}) == RunnerModel("fixed", "pinned")
    assert resolve_runner_model(None, {}) == RunnerModel("second", "provider_default")
    assert resolve_runner_model("utility-default", {}) == RunnerModel(None, "runner_default_unverified")


def test_cli_protocol_and_unavailable_catalog(tmp_path: Path) -> None:
    cli = tmp_path / "codex"
    cli.write_text("""#!/bin/sh
test "$1" = app-server || exit 1
read -r init
echo '{"id":1,"result":{}}'
read -r initialized
read -r request
echo '{"id":2,"result":{"data":[{"model":"fresh","isDefault":true}]}}'
""")
    cli.chmod(0o755)
    env = {**os.environ, "PATH": str(tmp_path)}
    assert resolve_runner_model(None, env) == RunnerModel("fresh", "provider_default")
    cli.write_text("#!/bin/sh\nread -r init\nread -r next\n")
    assert resolve_runner_model(None, env, timeout=0.1) == RunnerModel(None, "runner_default_unverified")
    cli.unlink()
    assert resolve_runner_model(None, env).model is None
