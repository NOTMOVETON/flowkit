"""Private, atomic files in the user's data directory, numbered across all targets."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Iterator

from ..errors import KernelError
from ..fields import is_name, name
from ..io.files import MAX_FILE_BYTES, list_entries, lock, read_text, write_bytes
from ..io.paths import join
from ..schema import json_text

_NUMBER = re.compile(r"[1-9][0-9]{0,17}")
_FIELDS = frozenset({"format", "id", "target", "time", "status", "words", "expected", "actual", "cause",
                     "project", "instance", "skill", "extension", "flowkit_version", "session", "texts", "works",
                     "commands", "files", "closed", "outcome", "version", "note"})


def now() -> str:
    """Get the timestamp of an event on this machine."""
    return datetime.now(timezone.utc).isoformat()


def _encode(item: dict[str, Any]) -> bytes:
    data = json_text(item).encode()
    if len(data) > MAX_FILE_BYTES:
        raise KernelError("file_too_large", "The whole remark would exceed 16 MiB. Include fewer examples.")
    return data


def _damaged() -> KernelError:
    return KernelError("invalid_feedback", "A remark is damaged. Check the files in the feedback data folder.")


class Remarks:
    """Store each remark with its copies in one file. Opening any path starts at the file system root."""

    def __init__(self, data: Path) -> None:
        self._root = Path(data.anchor)
        self._folder = (data / "feedback").relative_to(self._root).as_posix()
        self._lock = join(self._folder, ".lock")

    def _entries(self, target: str | None = None) -> Iterator[tuple[str, str]]:
        targets = [name(target, "target")] if target else list_entries(self._root, self._folder)
        for folder in targets:
            if is_name(folder):
                for file in list_entries(self._root, join(self._folder, folder)):
                    if file.endswith(".json") and _NUMBER.fullmatch(file[:-5]):
                        yield folder, file[:-5]

    def _path(self, target: str, number: str) -> str:
        return join(self._folder, f"{target}/{number}.json")

    def _read(self, target: str, number: str) -> dict[str, Any]:
        text = read_text(self._root, self._path(target, number), reject_hardlinks=True)
        try:
            item = json.loads(text)
            if (not isinstance(item, dict) or item.keys() - _FIELDS or type(item.get("format")) is not int
                    or item["format"] != 1 or item["id"] != number or item["target"] != target
                    or item["status"] not in ("open", "closed")
                    or not all(isinstance(item[key], list) for key in ("files", "commands", "texts", "works"))
                    or not all(isinstance(item[key], str) for key in ("time", "words", "actual", "expected", "project"))
                    or not isinstance(item["session"], dict)
                    or not all(isinstance(file, dict) and isinstance(file.get("text"), str)
                               and file.get("copy") == n and isinstance(file.get("path"), str)
                               for n, file in enumerate(item["files"], 1))):
                raise _damaged()
            json_text(item)
            return item
        except (ValueError, KeyError, RecursionError) as exc:
            raise _damaged() from exc

    def add(self, target: str, data: dict[str, Any]) -> str:
        """Publish after validating all copies; failed preparation never consumes a number."""
        name(target, "target")
        with lock(self._root, self._lock):
            number = str(1 + max((int(n) for _, n in self._entries()), default=0))
            if not _NUMBER.fullmatch(number):
                raise _damaged()
            item = {"format": 1, "id": number, "target": target, "time": now(), "status": "open", **data}
            write_bytes(self._root, self._path(target, number), _encode(item), exclusive=True, private=True)
        return number

    def get(self, number: str) -> dict[str, Any]:
        """Look up a number even after the project or extension is gone."""
        matches = [target for target, n in self._entries() if n == number]
        if not matches:
            raise KernelError("feedback_not_found", "No such remark. Check the number with flowkit feedback list --all.")
        if len(matches) > 1:
            raise _damaged()
        return self._read(matches[0], number)

    def summaries(self, target: str | None, *, closed: bool) -> list[dict[str, Any]]:
        """List remarks without quoting the owner's notes or diagnostics."""
        keys = ("id", "target", "time", "status", "skill", "outcome")
        result = []
        for folder, number in self._entries(target):
            item = self._read(folder, number)
            if closed or item["status"] == "open":
                result.append({k: item[k] for k in keys if k in item})
        return sorted(result, key=lambda item: int(item["id"]))

    def close(self, number: str, outcome: dict[str, Any]) -> dict[str, Any]:
        """Settle an open remark once. Preserve all its recorded evidence."""
        with lock(self._root, self._lock):
            item = self.get(number)
            if item["status"] == "closed":
                raise KernelError("feedback_closed", f"Remark {number} was closed already. See flowkit feedback show "
                                  f"{number} for the outcome.")
            item.update(status="closed", closed=now(), **outcome)
            write_bytes(self._root, self._path(item["target"], number), _encode(item), private=True)
        return {key: item[key] for key in ("id", "target", "status", "outcome")}
