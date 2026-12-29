"""Resolve the provider's current recommendation on each turn, including resume."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RunnerModel:
    model: str | None
    source: str


def catalog_default(request: Callable[[str | None], dict[str, Any]]) -> str | None:
    cursor = None
    seen: set[str] = set()
    defaults = set()
    while True:
        page = request(cursor)
        for item in page["data"]:
            if item.get("hidden") or item.get("isDefault") is not True:
                continue
            name = item.get("model")
            if isinstance(name, str) and name.strip() and not name.startswith("-"):
                defaults.add(name.strip())
        cursor = page.get("nextCursor")
        if cursor is None:
            return defaults.pop() if len(defaults) == 1 else None
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            return None
        seen.add(cursor)


def read_catalog_default(env: dict[str, str], timeout: float) -> str | None:
    """Query the same CLI account without sending project data or starting inference."""
    with tempfile.TemporaryDirectory(prefix="tablex-catalog-") as root, subprocess.Popen(
        ["codex", "app-server"], cwd=root, env=env, text=True, encoding="utf-8",
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as proc:
        source, sink = proc.stdout, proc.stdin
        assert source is not None and sink is not None
        timer = threading.Timer(timeout, proc.kill)
        timer.daemon = True
        timer.start()
        index = 0

        def call(method: str, params: dict[str, Any]) -> dict[str, Any]:
            nonlocal index
            index += 1
            sink.write(json.dumps({"method": method, "id": index, "params": params}) + "\n")
            sink.flush()
            for line in source:
                msg = json.loads(line)
                if msg.get("id") == index:
                    result = msg.get("result")
                    if isinstance(result, dict):
                        return result
                    break
            raise ValueError("Provider model catalog unavailable")

        try:
            call("initialize", {"clientInfo": {"name": "tablex", "title": "Tablex", "version": "1"}})
            sink.write('{"method":"initialized","params":{}}\n')
            return catalog_default(lambda cursor: call("model/list", {"cursor": cursor, "includeHidden": False}))
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def resolve_runner_model(requested: str | None, env: dict[str, str], *, timeout: float = 3.0) -> RunnerModel:
    requested = (requested or "").strip()
    if requested not in {"", "default", "codex-default", "utility-default"}:
        return RunnerModel(requested, "pinned")
    try:
        model = read_catalog_default(env, timeout)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        model = None
    # On an old or offline CLI preserve its own selection. No saved model is promoted
    # to the next default and no chronological ordering is inferred from names.
    return RunnerModel(model, "provider_default" if model else "runner_default_unverified")
