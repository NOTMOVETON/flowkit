"""Helpers of the wrapper tests."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Callable

from flowkit.adapters.common.host import run_hook
from flowkit.adapters.hosts import HOSTS
from flowkit.kernel import api

REPOSITORY = Path(__file__).resolve().parents[2]


class Space:
    """A project folder prepared through the kernel."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def ok(self, command: str, **args: Any) -> dict[str, Any]:
        result = api.dispatch(command, args, session="owner", human=True, root=self.root)
        assert result["ok"], result
        return result

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def notes(self, instance: str = "notes") -> dict[str, dict[str, Any]]:
        return {item["path"]: item for item in self.ok("map", instance=instance)["files"]}


class FakeKernel:
    """Answers commands from a table: a result, or a function of the arguments."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, dict[str, Any], str | None]] = []
        self.pauses: list[float] = []

    def __call__(self, command: str, args: dict[str, Any], *, session: str | None = None,
                 root: Path | None = None, cancelled: Callable[[], bool] | None = None) -> dict[str, Any]:
        self.calls.append((command, args, session))
        answer = self.answers.get(command)
        if answer is None:
            return {"ok": False, "error": {"code": "unknown_command", "message": command, "details": {}}}
        found = answer(args) if callable(answer) else answer
        return found if "ok" in found else {"ok": True, **found}

    def named(self, command: str) -> list[dict[str, Any]]:
        return [args for name, args, _ in self.calls if name == command]


def hook(host: str, services, payload: dict[str, Any] | str, event: str | None = None):
    """Run a hook as the command line does; return its JSON answer, its stderr and the exit code."""
    text = payload if isinstance(payload, str) else json.dumps(payload)
    stdout, stderr = io.StringIO(), io.StringIO()
    code = run_hook(HOSTS[host], event, services, io.StringIO(text), stdout, stderr)
    return json.loads(stdout.getvalue()) if stdout.getvalue() else None, stderr.getvalue(), code


def context(answer: dict[str, Any] | None) -> str:
    """Return the text an answer gives to the model."""
    return answer["hookSpecificOutput"].get("additionalContext", "") if answer else ""
